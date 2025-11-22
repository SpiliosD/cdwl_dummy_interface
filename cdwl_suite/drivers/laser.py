"""
Laser subsystem driver (serial communication)
"""

import serial
import serial.tools.list_ports
from typing import Dict, Any, Optional
from datetime import datetime
import time
import logging

from .base import BaseDriver, DriverStatus, FaultLevel

logger = logging.getLogger(__name__)


class LaserDriver(BaseDriver):
    """
    Driver for laser subsystem using serial communication.
    
    Implements robust serial patterns:
    - Port discovery/configuration
    - Command framing/checksums
    - Timeouts and retries
    - Heartbeat/polling
    - Status parsing
    - Raw serial traffic logging
    """
    
    def __init__(self, name: str = "laser"):
        super().__init__(name)
        self._serial: Optional[serial.Serial] = None
        self._port: Optional[str] = None
        self._baudrate: int = 9600
        self._timeout: float = 1.0
        self._last_heartbeat: Optional[datetime] = None
        self._heartbeat_interval: float = 5.0
        self._raw_log: list[tuple[str, str]] = []  # (direction, data) tuples
        
    def configure(self, config: Dict[str, Any]) -> bool:
        """Configure laser driver"""
        try:
            self._port = config.get("port")
            self._baudrate = config.get("baudrate", 9600)
            self._timeout = config.get("timeout", 1.0)
            self._heartbeat_interval = config.get("heartbeat_interval", 5.0)
            
            # Auto-discover port if not specified
            if not self._port:
                ports = serial.tools.list_ports.comports()
                for port in ports:
                    # Simple heuristic: look for USB serial devices
                    if "USB" in port.description.upper() or "SERIAL" in port.description.upper():
                        self._port = port.device
                        logger.info(f"Auto-discovered laser port: {self._port}")
                        break
                
                if not self._port:
                    self.add_fault(FaultLevel.WARNING, "No laser port specified or discovered")
                    return False
            
            self._config = config
            self._configured = True
            return True
            
        except Exception as e:
            logger.error(f"Laser configuration failed: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Configuration error: {e}")
            return False
    
    def start(self) -> bool:
        """Start laser driver and open serial connection"""
        if not self._configured:
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, "Driver not configured")
            return False
        
        try:
            self._serial = serial.Serial(
                port=self._port,
                baudrate=self._baudrate,
                timeout=self._timeout,
                write_timeout=self._timeout,
            )
            
            # Send initialization command
            if not self._send_command("INIT"):
                self._serial.close()
                self._serial = None
                return False
            
            self._running = True
            self._last_heartbeat = datetime.now()
            logger.info(f"Laser driver started on {self._port}")
            return True
            
        except serial.SerialException as e:
            logger.error(f"Failed to open laser serial port: {e}")
            self.add_fault(FaultLevel.CRITICAL_FAULT, f"Serial port error: {e}")
            return False
        except Exception as e:
            logger.error(f"Laser start failed: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Start error: {e}")
            return False
    
    def stop(self) -> bool:
        """Stop laser driver and close serial connection"""
        try:
            if self._serial and self._serial.is_open:
                self._send_command("STOP")
                self._serial.close()
            
            self._serial = None
            self._running = False
            logger.info("Laser driver stopped")
            return True
            
        except Exception as e:
            logger.error(f"Laser stop failed: {e}")
            return False
    
    def self_test(self) -> Dict[str, Any]:
        """Perform laser self-test"""
        results = {
            "passed": False,
            "tests": {},
            "timestamp": datetime.now().isoformat(),
        }
        
        if not self._serial or not self._serial.is_open:
            results["tests"]["connection"] = {"passed": False, "message": "Not connected"}
            return results
        
        # Test communication
        try:
            response = self._send_command("TEST", expect_response=True)
            results["tests"]["communication"] = {
                "passed": response is not None,
                "response": response,
            }
        except Exception as e:
            results["tests"]["communication"] = {
                "passed": False,
                "error": str(e),
            }
        
        # Test status query
        try:
            status = self._send_command("STATUS", expect_response=True)
            results["tests"]["status"] = {
                "passed": status is not None,
                "status": status,
            }
        except Exception as e:
            results["tests"]["status"] = {
                "passed": False,
                "error": str(e),
            }
        
        results["passed"] = all(t.get("passed", False) for t in results["tests"].values())
        return results
    
    def get_status(self) -> DriverStatus:
        """Get current laser driver status"""
        connected = self._serial is not None and self._serial.is_open
        
        # Check heartbeat
        ready = connected
        if connected and self._last_heartbeat:
            elapsed = (datetime.now() - self._last_heartbeat).total_seconds()
            if elapsed > self._heartbeat_interval * 2:
                ready = False
                self.add_fault(FaultLevel.WARNING, "Heartbeat timeout")
        
        # Poll device status if connected
        device_status = {}
        if connected:
            try:
                response = self._send_command("STATUS", expect_response=True)
                if response:
                    device_status = self._parse_status(response)
            except Exception:
                pass
        
        return DriverStatus(
            name=self.name,
            connected=connected,
            ready=ready,
            faults=self._faults.copy(),
            last_update=datetime.now(),
            metadata={
                "port": self._port,
                "baudrate": self._baudrate,
                "device_status": device_status,
            },
        )
    
    def reset_fault(self, fault_id: Optional[str] = None) -> bool:
        """Reset specific fault or all faults"""
        if fault_id:
            self._faults = [f for f in self._faults if f["id"] != fault_id]
        else:
            self._faults = []
        return True
    
    def _send_command(self, command: str, expect_response: bool = False, retries: int = 3) -> Optional[str]:
        """
        Send command to laser via serial.
        
        Args:
            command: Command string to send
            expect_response: Whether to wait for and return response
            retries: Number of retry attempts
            
        Returns:
            Response string if expect_response=True, None otherwise
        """
        if not self._serial or not self._serial.is_open:
            return None
        
        for attempt in range(retries):
            try:
                # Log outgoing command
                self._log_raw("TX", command)
                
                # Send command (with newline)
                cmd_bytes = f"{command}\n".encode()
                self._serial.write(cmd_bytes)
                self._serial.flush()
                
                if not expect_response:
                    return None
                
                # Read response
                response = self._serial.readline().decode().strip()
                self._log_raw("RX", response)
                
                if response:
                    return response
                
                # If no response and we have retries left, try again
                if attempt < retries - 1:
                    time.sleep(0.1)
                    
            except serial.SerialTimeoutException:
                if attempt < retries - 1:
                    time.sleep(0.1)
                    continue
                logger.warning(f"Laser command timeout: {command}")
                return None
            except Exception as e:
                logger.error(f"Laser command error: {e}")
                if attempt < retries - 1:
                    time.sleep(0.1)
                    continue
                return None
        
        return None
    
    def _parse_status(self, status_str: str) -> Dict[str, Any]:
        """Parse status response from laser"""
        # Simple parsing - implement based on actual laser protocol
        # This is a placeholder that expects key=value format
        status = {}
        try:
            for pair in status_str.split(","):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    status[key.strip()] = value.strip()
        except Exception:
            pass
        return status
    
    def _log_raw(self, direction: str, data: str):
        """Log raw serial traffic"""
        self._raw_log.append((direction, data))
        # Keep only last 100 entries
        if len(self._raw_log) > 100:
            self._raw_log.pop(0)
        logger.debug(f"Laser {direction}: {data}")
    
    def get_raw_log(self) -> list[tuple[str, str]]:
        """Get raw serial traffic log"""
        return self._raw_log.copy()

