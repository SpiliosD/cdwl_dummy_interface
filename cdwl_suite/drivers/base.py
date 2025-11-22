"""
Base driver interface and common functionality
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json


class FaultLevel(Enum):
    """Fault severity levels"""
    INFO = "INFO"
    WARNING = "WARNING"
    RECOVERABLE_FAULT = "RECOVERABLE_FAULT"
    CRITICAL_FAULT = "CRITICAL_FAULT"


@dataclass
class DriverStatus:
    """Driver status information"""
    name: str
    connected: bool
    ready: bool
    faults: list[Dict[str, Any]]
    last_update: datetime
    metadata: Dict[str, Any]


class BaseDriver(ABC):
    """
    Base class for all hardware drivers.
    
    All drivers must implement:
    - configure(config)
    - start()
    - stop()
    - self_test()
    - get_status()
    - reset_fault()
    """
    
    def __init__(self, name: str):
        self.name = name
        self._configured = False
        self._running = False
        self._faults: list[Dict[str, Any]] = []
        self._config: Optional[Dict[str, Any]] = None
        
    @abstractmethod
    def configure(self, config: Dict[str, Any]) -> bool:
        """
        Configure the driver with the given configuration.
        
        Args:
            config: Driver-specific configuration dictionary
            
        Returns:
            True if configuration successful, False otherwise
        """
        pass
    
    @abstractmethod
    def start(self) -> bool:
        """
        Start the driver and begin operation.
        
        Returns:
            True if start successful, False otherwise
        """
        pass
    
    @abstractmethod
    def stop(self) -> bool:
        """
        Stop the driver and halt operation.
        
        Returns:
            True if stop successful, False otherwise
        """
        pass
    
    @abstractmethod
    def self_test(self) -> Dict[str, Any]:
        """
        Perform a self-test of the driver.
        
        Returns:
            Dictionary with test results
        """
        pass
    
    @abstractmethod
    def get_status(self) -> DriverStatus:
        """
        Get current driver status.
        
        Returns:
            DriverStatus object with current state
        """
        pass
    
    @abstractmethod
    def reset_fault(self, fault_id: Optional[str] = None) -> bool:
        """
        Reset a specific fault or all faults.
        
        Args:
            fault_id: Specific fault ID to reset, or None for all faults
            
        Returns:
            True if reset successful, False otherwise
        """
        pass
    
    def add_fault(self, level: FaultLevel, message: str, component: Optional[str] = None) -> str:
        """
        Add a fault to the driver's fault list.
        
        Args:
            level: Fault severity level
            message: Human-readable fault message
            component: Optional component identifier
            
        Returns:
            Fault ID
        """
        fault_id = hashlib.md5(f"{self.name}:{datetime.now().isoformat()}:{message}".encode()).hexdigest()[:8]
        fault = {
            "id": fault_id,
            "level": level.value,
            "message": message,
            "component": component or self.name,
            "timestamp": datetime.now().isoformat(),
        }
        self._faults.append(fault)
        return fault_id
    
    def clear_faults(self, level: Optional[FaultLevel] = None):
        """Clear faults, optionally filtered by level"""
        if level:
            self._faults = [f for f in self._faults if f["level"] != level.value]
        else:
            self._faults = []
    
    def get_version_hash(self) -> str:
        """Get version hash for provenance"""
        config_str = json.dumps(self._config or {}, sort_keys=True)
        return hashlib.sha256(f"{self.__class__.__name__}:{config_str}".encode()).hexdigest()[:16]

