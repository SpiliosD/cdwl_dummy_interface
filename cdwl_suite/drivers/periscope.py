"""
Periscope/beam-steering subsystem driver (serial communication)
"""

import serial
import serial.tools.list_ports
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
import time
import logging

from .base import BaseDriver, DriverStatus, FaultLevel

logger = logging.getLogger(__name__)


class PeriscopeDriver(BaseDriver):
    """
    Driver for periscope/beam-steering subsystem using serial communication.
    
    Supports:
    - Azimuth/elevation positioning
    - Continuous and step-dwell scanning
    - Position feedback
    - Settling detection
    """
    
    def __init__(self, name: str = "periscope"):
        super().__init__(name)
        self._serial: Optional[serial.Serial] = None
        self._port: Optional[str] = None
        self._baudrate: int = 9600
        self._timeout: float = 1.0
        self._current_azimuth: float = 0.0
        self._current_elevation: float = 0.0
        self._target_azimuth: Optional[float] = None
        self._target_elevation: Optional[float] = None
        self._settle_threshold: float = 0.1  # degrees
        self._settle_time: float = 0.5  # seconds
        self._raw_log: list[tuple[str, str]] = []
        
    def configure(self, config: Dict[str, Any]) -> bool:
        """Configure periscope driver"""
        try:
            self._port = config.get("port")
            self._baudrate = config.get("baudrate", 9600)
            self._timeout = config.get("timeout", 1.0)
            self._settle_threshold = config.get("settle_threshold", 0.1)
            self._settle_time = config.get("settle_time", 0.5)
            
            # Auto-discover port if not specified
            if not self._port:
                ports = serial.tools.list_ports.comports()
                for port in ports:
                    if "USB" in port.description.upper() or "SERIAL" in port.description.upper():
                        self._port = port.device
                        logger.info(f"Auto-discovered periscope port: {self._port}")
                        break
                
                if not self._port:
                    self.add_fault(FaultLevel.WARNING, "No periscope port specified or discovered")
                    return False
            
            self._config = config
            self._configured = True
            return True
            
        except Exception as e:
            logger.error(f"Periscope configuration failed: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Configuration error: {e}")
            return False
    
    def start(self) -> bool:
        """Start periscope driver"""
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
            
            # Initialize and home
            if not self._send_command("INIT"):
                self._serial.close()
                self._serial = None
                return False
            
            # Get current position
            pos = self.get_position()
            if pos:
                self._current_azimuth, self._current_elevation = pos
            
            self._running = True
            logger.info(f"Periscope driver started on {self._port}")
            return True
            
        except serial.SerialException as e:
            logger.error(f"Failed to open periscope serial port: {e}")
            self.add_fault(FaultLevel.CRITICAL_FAULT, f"Serial port error: {e}")
            return False
        except Exception as e:
            logger.error(f"Periscope start failed: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Start error: {e}")
            return False
    
    def stop(self) -> bool:
        """Stop periscope driver"""
        try:
            if self._serial and self._serial.is_open:
                self._send_command("STOP")
                self._serial.close()
            
            self._serial = None
            self._running = False
            logger.info("Periscope driver stopped")
            return True
            
        except Exception as e:
            logger.error(f"Periscope stop failed: {e}")
            return False
    
    def self_test(self) -> Dict[str, Any]:
        """Perform periscope self-test"""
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
            results["tests"]["communication"] = {"passed": False, "error": str(e)}
        
        # Test position query
        try:
            pos = self.get_position()
            results["tests"]["position"] = {
                "passed": pos is not None,
                "position": pos,
            }
        except Exception as e:
            results["tests"]["position"] = {"passed": False, "error": str(e)}
        
        results["passed"] = all(t.get("passed", False) for t in results["tests"].values())
        return results
    
    def get_status(self) -> DriverStatus:
        """Get current periscope driver status"""
        connected = self._serial is not None and self._serial.is_open
        
        # Get current position
        pos = self.get_position()
        if pos:
            self._current_azimuth, self._current_elevation = pos
        
        ready = connected and pos is not None
        
        return DriverStatus(
            name=self.name,
            connected=connected,
            ready=ready,
            faults=self._faults.copy(),
            last_update=datetime.now(),
            metadata={
                "port": self._port,
                "azimuth": self._current_azimuth,
                "elevation": self._current_elevation,
                "target_azimuth": self._target_azimuth,
                "target_elevation": self._target_elevation,
            },
        )
    
    def reset_fault(self, fault_id: Optional[str] = None) -> bool:
        """Reset specific fault or all faults"""
        if fault_id:
            self._faults = [f for f in self._faults if f["id"] != fault_id]
        else:
            self._faults = []
        return True
    
    def set_position(self, azimuth: float, elevation: float) -> bool:
        """
        Set target azimuth and elevation.
        
        Args:
            azimuth: Target azimuth in degrees (0-360)
            elevation: Target elevation in degrees (-90 to 90)
            
        Returns:
            True if command accepted, False otherwise
        """
        if not self._running:
            return False
        
        # Normalize azimuth to 0-360
        azimuth = azimuth % 360.0
        elevation = max(-90.0, min(90.0, elevation))
        
        try:
            cmd = f"POS {azimuth:.2f} {elevation:.2f}"
            response = self._send_command(cmd, expect_response=True)
            
            if response and "OK" in response.upper():
                self._target_azimuth = azimuth
                self._target_elevation = elevation
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to set periscope position: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Position error: {e}")
            return False
    
    def get_position(self) -> Optional[Tuple[float, float]]:
        """
        Get current azimuth and elevation.
        
        Returns:
            Tuple of (azimuth, elevation) or None if error
        """
        if not self._serial or not self._serial.is_open:
            return None
        
        try:
            response = self._send_command("POS?", expect_response=True)
            if response:
                # Parse response (expected format: "AZ=xxx EL=xxx" or "xxx,xxx")
                parts = response.split()
                if len(parts) >= 2:
                    # Try key=value format
                    az_str = None
                    el_str = None
                    for part in parts:
                        if part.startswith("AZ="):
                            az_str = part.split("=")[1]
                        elif part.startswith("EL="):
                            el_str = part.split("=")[1]
                    
                    if az_str and el_str:
                        az = float(az_str)
                        el = float(el_str)
                        self._current_azimuth = az
                        self._current_elevation = el
                        return (az, el)
                    
                    # Try comma-separated format
                    if "," in response:
                        az, el = map(float, response.split(","))
                        self._current_azimuth = az
                        self._current_elevation = el
                        return (az, el)
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get periscope position: {e}")
            return None
    
    def is_settled(self) -> bool:
        """Check if periscope has settled at target position"""
        if self._target_azimuth is None or self._target_elevation is None:
            return True
        
        pos = self.get_position()
        if not pos:
            return False
        
        az, el = pos
        az_diff = abs(az - self._target_azimuth)
        el_diff = abs(el - self._target_elevation)
        
        # Normalize azimuth difference (handle wrap-around)
        az_diff = min(az_diff, 360.0 - az_diff)
        
        return az_diff < self._settle_threshold and el_diff < self._settle_threshold
    
    def _send_command(self, command: str, expect_response: bool = False, retries: int = 3) -> Optional[str]:
        """Send command to periscope via serial"""
        if not self._serial or not self._serial.is_open:
            return None
        
        for attempt in range(retries):
            try:
                self._log_raw("TX", command)
                cmd_bytes = f"{command}\n".encode()
                self._serial.write(cmd_bytes)
                self._serial.flush()
                
                if not expect_response:
                    return None
                
                response = self._serial.readline().decode().strip()
                self._log_raw("RX", response)
                
                if response:
                    return response
                
                if attempt < retries - 1:
                    time.sleep(0.1)
                    
            except serial.SerialTimeoutException:
                if attempt < retries - 1:
                    time.sleep(0.1)
                    continue
                return None
            except Exception as e:
                logger.error(f"Periscope command error: {e}")
                if attempt < retries - 1:
                    time.sleep(0.1)
                    continue
                return None
        
        return None
    
    def _log_raw(self, direction: str, data: str):
        """Log raw serial traffic"""
        self._raw_log.append((direction, data))
        if len(self._raw_log) > 100:
            self._raw_log.pop(0)
        logger.debug(f"Periscope {direction}: {data}")

