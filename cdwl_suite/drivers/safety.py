"""
Safety/interlocks/shutter subsystem driver
"""

from typing import Dict, Any, Optional
from datetime import datetime
import logging

from .base import BaseDriver, DriverStatus, FaultLevel

logger = logging.getLogger(__name__)


class SafetyDriver(BaseDriver):
    """
    Driver for safety subsystem (interlocks, shutter).
    
    This driver has HIGHEST PRIORITY and can force SAFE state
    regardless of other layers.
    """
    
    def __init__(self, name: str = "safety"):
        super().__init__(name)
        self._shutter_open: bool = False
        self._interlocks_ok: bool = True
        self._emergency_stop: bool = False
        self._safe_state_forced: bool = False
        
    def configure(self, config: Dict[str, Any]) -> bool:
        """Configure safety driver"""
        try:
            # Safety configuration is minimal - safety is always active
            self._config = config
            self._configured = True
            return True
            
        except Exception as e:
            logger.error(f"Safety configuration failed: {e}")
            self.add_fault(FaultLevel.CRITICAL_FAULT, f"Configuration error: {e}")
            return False
    
    def start(self) -> bool:
        """Start safety driver (always starts in safe state)"""
        try:
            self._shutter_open = False
            self._interlocks_ok = True
            self._emergency_stop = False
            self._safe_state_forced = False
            self._running = True
            logger.info("Safety driver started (safe state)")
            return True
            
        except Exception as e:
            logger.error(f"Safety start failed: {e}")
            self.add_fault(FaultLevel.CRITICAL_FAULT, f"Start error: {e}")
            return False
    
    def stop(self) -> bool:
        """Stop safety driver (forces safe state)"""
        try:
            self._shutter_open = False
            self._emergency_stop = True
            self._safe_state_forced = True
            self._running = False
            logger.info("Safety driver stopped (safe state enforced)")
            return True
            
        except Exception as e:
            logger.error(f"Safety stop failed: {e}")
            return False
    
    def self_test(self) -> Dict[str, Any]:
        """Perform safety self-test"""
        results = {
            "passed": False,
            "tests": {},
            "timestamp": datetime.now().isoformat(),
        }
        
        # Test interlock status
        results["tests"]["interlocks"] = {
            "passed": self._interlocks_ok,
            "status": "OK" if self._interlocks_ok else "FAULT",
        }
        
        # Test shutter control
        try:
            old_state = self._shutter_open
            self.set_shutter(False)
            closed = not self._shutter_open
            self.set_shutter(old_state)
            results["tests"]["shutter"] = {"passed": closed}
        except Exception as e:
            results["tests"]["shutter"] = {"passed": False, "error": str(e)}
        
        results["passed"] = all(t.get("passed", False) for t in results["tests"].values())
        return results
    
    def get_status(self) -> DriverStatus:
        """Get current safety driver status"""
        safe = not self._shutter_open and self._interlocks_ok and not self._emergency_stop
        
        return DriverStatus(
            name=self.name,
            connected=True,
            ready=safe,
            faults=self._faults.copy(),
            last_update=datetime.now(),
            metadata={
                "shutter_open": self._shutter_open,
                "interlocks_ok": self._interlocks_ok,
                "emergency_stop": self._emergency_stop,
                "safe_state_forced": self._safe_state_forced,
                "is_safe": safe,
            },
        )
    
    def reset_fault(self, fault_id: Optional[str] = None) -> bool:
        """Reset specific fault or all faults"""
        if fault_id:
            self._faults = [f for f in self._faults if f["id"] != fault_id]
        else:
            self._faults = []
        
        # Resetting faults doesn't automatically clear emergency stop
        # That requires explicit emergency_stop_reset()
        return True
    
    def set_shutter(self, open: bool) -> bool:
        """
        Set shutter state.
        
        Args:
            open: True to open shutter, False to close
            
        Returns:
            True if command accepted, False if blocked by safety
        """
        if self._emergency_stop or not self._interlocks_ok:
            self._shutter_open = False
            self.add_fault(FaultLevel.CRITICAL_FAULT, "Shutter blocked by safety interlock")
            return False
        
        self._shutter_open = open
        logger.info(f"Shutter {'opened' if open else 'closed'}")
        return True
    
    def set_interlock(self, ok: bool) -> bool:
        """
        Set interlock status.
        
        Args:
            ok: True if interlocks are OK, False if faulted
            
        Returns:
            True
        """
        self._interlocks_ok = ok
        if not ok:
            self._shutter_open = False
            self.add_fault(FaultLevel.CRITICAL_FAULT, "Interlock fault detected")
            logger.warning("Interlock fault - shutter closed")
        return True
    
    def emergency_stop(self) -> bool:
        """
        Trigger emergency stop.
        
        This forces SAFE state and cannot be overridden.
        
        Returns:
            True
        """
        self._emergency_stop = True
        self._shutter_open = False
        self._safe_state_forced = True
        self.add_fault(FaultLevel.CRITICAL_FAULT, "Emergency stop activated")
        logger.critical("EMERGENCY STOP ACTIVATED")
        return True
    
    def emergency_stop_reset(self) -> bool:
        """
        Reset emergency stop (requires explicit operator action).
        
        Returns:
            True if reset successful
        """
        if not self._interlocks_ok:
            return False
        
        self._emergency_stop = False
        self._safe_state_forced = False
        self.clear_faults()
        logger.info("Emergency stop reset")
        return True
    
    def is_safe(self) -> bool:
        """Check if system is in safe state"""
        return not self._shutter_open and self._interlocks_ok and not self._emergency_stop
    
    def is_safe_state_forced(self) -> bool:
        """Check if safe state is currently forced"""
        return self._safe_state_forced

