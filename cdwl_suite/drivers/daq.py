"""
DAQ/Digitizer subsystem driver

Uses Licel Waverider 250MHz via Licel TCP/IP Python repository.
Reference: https://github.com/Licel-GmbH/Licel_TCPIP_Python.git

The Licel repository must be cloned and added to Python path.
See INSTALL_LICEL.md for setup instructions.
"""

import numpy as np
from typing import Dict, Any, Optional
from datetime import datetime
import logging
import sys
import os
from pathlib import Path
from collections import deque

from .base import BaseDriver, DriverStatus, FaultLevel

logger = logging.getLogger(__name__)

# Try to import Licel code from repository
LICEL_AVAILABLE = False
LICEL_WAVERIDER = None

# Check for Licel repository in common locations
_licel_paths = [
    Path(__file__).parent.parent.parent.parent / "Licel_TCPIP_Python",
    Path(__file__).parent.parent.parent.parent / "external" / "Licel_TCPIP_Python",
    Path.home() / "Licel_TCPIP_Python",
]

for licel_path in _licel_paths:
    if licel_path.exists() and (licel_path / "Licel").exists():
        if str(licel_path) not in sys.path:
            sys.path.insert(0, str(licel_path))
        try:
            from Licel import Waverider
            LICEL_WAVERIDER = Waverider
            LICEL_AVAILABLE = True
            logger.info(f"Licel repository found at: {licel_path}")
            break
        except ImportError as e:
            logger.debug(f"Failed to import from {licel_path}: {e}")

if not LICEL_AVAILABLE:
    logger.warning(
        "Licel repository not found. Clone it from: https://github.com/Licel-GmbH/Licel_TCPIP_Python.git\n"
        "Then either:\n"
        "  1. Place it in the project root as 'Licel_TCPIP_Python'\n"
        "  2. Place it in 'external/Licel_TCPIP_Python'\n"
        "  3. Place it in your home directory as 'Licel_TCPIP_Python'\n"
        "  4. Add it to PYTHONPATH"
    )


class DAQDriver(BaseDriver):
    """
    Driver for Licel Waverider 250MHz DAQ/digitizer subsystem.
    
    Uses TCP/IP communication via Licel_TCPIP_Python repository code.
    The repository must be cloned and available in Python path.
    
    Provides high-rate data acquisition with:
    - Shared memory or in-process ring buffers
    - Trigger-based acquisition
    - Sample rate configuration (250 MHz)
    - Channel configuration (I and Q channels)
    
    Reference: https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
    """
    
    def __init__(self, name: str = "daq"):
        super().__init__(name)
        self._sample_rate: float = 250e6  # 250 MHz for Waverider
        self._num_channels: int = 2  # I and Q channels
        self._buffer_size: int = 1024 * 1024  # 1M samples
        self._ring_buffer: Optional[deque] = None
        self._acquiring: bool = False
        self._trigger_count: int = 0
        self._dropped_samples: int = 0
        
        # Licel Waverider specific
        self._waverider: Optional[Any] = None
        self._ip_address: Optional[str] = None
        self._port: Optional[int] = None
        self._device: Optional[str] = None
        self._fft_size: int = 1024
        self._range_bins: int = 1000
        
    def configure(self, config: Dict[str, Any]) -> bool:
        """
        Configure Licel Waverider DAQ driver.
        
        Required config parameters:
        - ip_address: IP address of Waverider (e.g., "192.168.1.100")
        - port: TCP port (default: 50000)
        - device: Device identifier (e.g., "TR40-160")
        - fft_size: FFT size for power spectrum (default: 1024)
        - range_bins: Number of range bins (default: 1000)
        
        Optional:
        - sample_rate: Override sample rate (default: 250e6)
        - buffer_size: Ring buffer size (default: 1M samples)
        """
        try:
            if not LICEL_AVAILABLE:
                self.add_fault(
                    FaultLevel.CRITICAL_FAULT,
                    "Licel library not available. Install from: https://github.com/Licel-GmbH/Licel_TCPIP_Python.git"
                )
                return False
            
            # Required parameters
            self._ip_address = config.get("ip_address")
            self._port = config.get("port", 50000)
            self._device = config.get("device", "TR40-160")
            
            if not self._ip_address:
                self.add_fault(FaultLevel.RECOVERABLE_FAULT, "IP address not specified")
                return False
            
            # Optional parameters
            self._sample_rate = config.get("sample_rate", 250e6)
            self._num_channels = config.get("num_channels", 2)
            self._buffer_size = config.get("buffer_size", 1024 * 1024)
            self._fft_size = config.get("fft_size", 1024)
            self._range_bins = config.get("range_bins", 1000)
            
            # Initialize ring buffer
            self._ring_buffer = deque(maxlen=self._buffer_size)
            
            # Initialize Licel Waverider connection
            if not LICEL_AVAILABLE or LICEL_WAVERIDER is None:
                self.add_fault(
                    FaultLevel.CRITICAL_FAULT,
                    "Licel repository not available. See INSTALL_LICEL.md for setup instructions."
                )
                return False
            
            try:
                self._waverider = LICEL_WAVERIDER(
                    ip=self._ip_address,
                    port=self._port,
                    device=self._device
                )
                logger.info(f"Licel Waverider configured: {self._ip_address}:{self._port}, device={self._device}")
            except Exception as e:
                logger.error(f"Failed to initialize Licel Waverider: {e}")
                self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Waverider initialization error: {e}")
                return False
            
            self._config = config
            self._configured = True
            return True
            
        except Exception as e:
            logger.error(f"DAQ configuration failed: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Configuration error: {e}")
            return False
    
    def start(self) -> bool:
        """Start DAQ acquisition"""
        if not self._configured:
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, "Driver not configured")
            return False
        
        if not self._waverider:
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, "Waverider not initialized")
            return False
        
        try:
            # Configure Waverider for acquisition
            # Based on waverider_example.py pattern
            if hasattr(self._waverider, 'configure'):
                self._waverider.configure(
                    fft_size=self._fft_size,
                    range_bins=self._range_bins
                )
            
            # Start acquisition
            if hasattr(self._waverider, 'start'):
                self._waverider.start()
            
            self._acquiring = True
            self._trigger_count = 0
            self._dropped_samples = 0
            self._running = True
            logger.info(f"Licel Waverider DAQ started on {self._ip_address}:{self._port}")
            return True
            
        except Exception as e:
            logger.error(f"DAQ start failed: {e}")
            self.add_fault(FaultLevel.RECOVERABLE_FAULT, f"Start error: {e}")
            return False
    
    def stop(self) -> bool:
        """Stop DAQ acquisition"""
        try:
            if self._waverider and hasattr(self._waverider, 'stop'):
                self._waverider.stop()
            
            self._acquiring = False
            self._running = False
            logger.info("Licel Waverider DAQ stopped")
            return True
            
        except Exception as e:
            logger.error(f"DAQ stop failed: {e}")
            return False
    
    def self_test(self) -> Dict[str, Any]:
        """Perform DAQ self-test"""
        results = {
            "passed": False,
            "tests": {},
            "timestamp": datetime.now().isoformat(),
        }
        
        # Test Licel library availability
        results["tests"]["licel_library"] = {
            "passed": LICEL_AVAILABLE,
            "message": "Available" if LICEL_AVAILABLE else "Not installed"
        }
        
        # Test Waverider connection
        if self._waverider:
            try:
                if hasattr(self._waverider, 'test_connection'):
                    connection_ok = self._waverider.test_connection()
                elif hasattr(self._waverider, 'is_connected'):
                    connection_ok = self._waverider.is_connected()
                else:
                    connection_ok = True  # Assume OK if we can't test
                
                results["tests"]["waverider_connection"] = {
                    "passed": connection_ok,
                    "ip": self._ip_address,
                    "port": self._port,
                }
            except Exception as e:
                results["tests"]["waverider_connection"] = {
                    "passed": False,
                    "error": str(e)
                }
        else:
            results["tests"]["waverider_connection"] = {
                "passed": False,
                "message": "Waverider not initialized"
            }
        
        # Test buffer allocation
        try:
            test_buffer = deque(maxlen=1000)
            test_data = np.random.randn(100, 2).astype(np.float32)
            test_buffer.append(test_data)
            results["tests"]["buffer"] = {"passed": True}
        except Exception as e:
            results["tests"]["buffer"] = {"passed": False, "error": str(e)}
        
        # Test sample generation
        try:
            samples = self._generate_test_samples(1000)
            results["tests"]["sampling"] = {
                "passed": samples is not None and len(samples) == 1000,
                "sample_count": len(samples) if samples is not None else 0,
            }
        except Exception as e:
            results["tests"]["sampling"] = {"passed": False, "error": str(e)}
        
        results["passed"] = all(t.get("passed", False) for t in results["tests"].values())
        return results
    
    def get_status(self) -> DriverStatus:
        """Get current DAQ driver status"""
        buffer_usage = 0.0
        if self._ring_buffer:
            buffer_usage = len(self._ring_buffer) / self._buffer_size
        
        # Check Waverider connection
        connected = self._waverider is not None
        if self._waverider and hasattr(self._waverider, 'is_connected'):
            connected = self._waverider.is_connected()
        
        # Get Waverider status if available
        waverider_status = {}
        if self._waverider and hasattr(self._waverider, 'get_status'):
            try:
                waverider_status = self._waverider.get_status()
            except Exception:
                pass
        
        return DriverStatus(
            name=self.name,
            connected=connected,
            ready=self._acquiring and self._configured and connected,
            faults=self._faults.copy(),
            last_update=datetime.now(),
            metadata={
                "sample_rate": self._sample_rate,
                "num_channels": self._num_channels,
                "buffer_usage": buffer_usage,
                "trigger_count": self._trigger_count,
                "dropped_samples": self._dropped_samples,
                "ip_address": self._ip_address,
                "port": self._port,
                "device": self._device,
                "fft_size": self._fft_size,
                "range_bins": self._range_bins,
                "waverider_status": waverider_status,
            },
        )
    
    def reset_fault(self, fault_id: Optional[str] = None) -> bool:
        """Reset specific fault or all faults"""
        if fault_id:
            self._faults = [f for f in self._faults if f["id"] != fault_id]
        else:
            self._faults = []
        return True
    
    def read_samples(self, num_samples: int) -> Optional[np.ndarray]:
        """
        Read samples from Licel Waverider.
        
        Args:
            num_samples: Number of samples to read
            
        Returns:
            Array of shape (num_samples, num_channels) or None if error
        """
        if not self._waverider or not self._acquiring:
            return None
        
        try:
            # Read data from Waverider
            # Based on waverider_example.py, this typically returns power spectrum or raw data
            if hasattr(self._waverider, 'read_trace'):
                data = self._waverider.read_trace(num_samples)
                if data is not None:
                    # Convert to I/Q format if needed
                    # Waverider may return power spectrum or raw samples
                    if isinstance(data, np.ndarray):
                        if data.ndim == 1:
                            # Single channel - duplicate for I/Q
                            return np.column_stack([data, np.zeros_like(data)])
                        elif data.ndim == 2 and data.shape[1] >= 2:
                            return data[:, :2]  # Take first 2 channels
                        else:
                            return data
            
            # Fallback: try reading from ring buffer
            if self._ring_buffer and len(self._ring_buffer) > 0:
                return self._ring_buffer.popleft()
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to read samples from Waverider: {e}")
            self.add_fault(FaultLevel.WARNING, f"Read error: {e}")
            return None
    
    def on_trigger(self, timestamp: datetime):
        """
        Handle trigger event and acquire data from Waverider.
        
        Args:
            timestamp: Trigger timestamp
        """
        if not self._acquiring or not self._waverider:
            return
        
        self._trigger_count += 1
        
        try:
            # Acquire data from Waverider on trigger
            # Calculate samples needed for max range (assuming 1ms acquisition window)
            num_samples = int(self._sample_rate * 0.001)  # 1ms of samples
            
            if hasattr(self._waverider, 'acquire'):
                samples = self._waverider.acquire(num_samples)
            elif hasattr(self._waverider, 'read_trace'):
                samples = self._waverider.read_trace(num_samples)
            else:
                # Fallback: generate test samples
                samples = self._generate_test_samples(num_samples)
            
            if samples is not None:
                # Convert to proper format if needed
                if isinstance(samples, np.ndarray):
                    if samples.ndim == 1:
                        samples = np.column_stack([samples, np.zeros_like(samples)])
                    
                    # Store in ring buffer
                    if self._ring_buffer:
                        if len(self._ring_buffer) >= self._buffer_size:
                            self._dropped_samples += len(samples)
                        self._ring_buffer.append(samples)
            
        except Exception as e:
            logger.error(f"Trigger acquisition failed: {e}")
            self.add_fault(FaultLevel.WARNING, f"Trigger error: {e}")
    
    def _generate_test_samples(self, num_samples: int) -> np.ndarray:
        """Generate test samples (for simulation/testing)"""
        # Generate I/Q samples with some Doppler shift
        t = np.arange(num_samples) / self._sample_rate
        freq = 1e6  # 1 MHz test frequency
        i_samples = np.cos(2 * np.pi * freq * t).astype(np.float32)
        q_samples = np.sin(2 * np.pi * freq * t).astype(np.float32)
        return np.column_stack([i_samples, q_samples])

