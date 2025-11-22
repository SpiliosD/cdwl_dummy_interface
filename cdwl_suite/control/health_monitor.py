"""
Health Monitor

Watches driver/service heartbeats and aggregates diagnostics.
"""

from typing import Dict, List, Callable
from datetime import datetime, timedelta
import logging

from ..drivers import BaseDriver

logger = logging.getLogger(__name__)


class HealthMonitor:
    """
    Health Monitor that watches driver/service health.
    
    Responsibilities:
    - Monitor driver heartbeats
    - Aggregate diagnostics
    - Apply recovery policies
    - Trigger SAFE on critical failures
    """
    
    def __init__(self, safe_state_callback: Callable[[], None]):
        self.safe_state_callback = safe_state_callback
        self._drivers: Dict[str, BaseDriver] = {}
        self._heartbeat_timeouts: Dict[str, float] = {}  # Driver name -> timeout seconds
        self._last_heartbeats: Dict[str, datetime] = {}
        self._fault_history: List[Dict] = []
        
    def register_driver(self, driver: BaseDriver, heartbeat_timeout: float = 10.0):
        """
        Register a driver for health monitoring.
        
        Args:
            driver: Driver to monitor
            heartbeat_timeout: Heartbeat timeout in seconds
        """
        self._drivers[driver.name] = driver
        self._heartbeat_timeouts[driver.name] = heartbeat_timeout
        self._last_heartbeats[driver.name] = datetime.now()
        logger.info(f"Registered driver for health monitoring: {driver.name}")
    
    def update(self):
        """Update health monitor (call periodically)"""
        now = datetime.now()
        
        for name, driver in self._drivers.items():
            # Check driver status
            status = driver.get_status()
            
            # Update heartbeat
            if status.connected:
                self._last_heartbeats[name] = now
            
            # Check for critical faults
            for fault in status.faults:
                if fault["level"] == "CRITICAL_FAULT":
                    logger.critical(f"Critical fault in {name}: {fault['message']}")
                    self._fault_history.append({
                        "driver": name,
                        "fault": fault,
                        "timestamp": now.isoformat(),
                    })
                    # Trigger SAFE state
                    self.safe_state_callback()
            
            # Check heartbeat timeout
            timeout = self._heartbeat_timeouts.get(name, 10.0)
            last_heartbeat = self._last_heartbeats.get(name)
            if last_heartbeat:
                elapsed = (now - last_heartbeat).total_seconds()
                if elapsed > timeout:
                    logger.warning(f"Heartbeat timeout for {name}: {elapsed:.1f}s > {timeout}s")
                    # Could trigger recovery or SAFE depending on driver importance
    
    def get_health_summary(self) -> Dict:
        """Get health summary for all drivers"""
        summary = {
            "timestamp": datetime.now().isoformat(),
            "drivers": {},
            "overall_health": "OK",
        }
        
        all_healthy = True
        
        for name, driver in self._drivers.items():
            status = driver.get_status()
            driver_health = {
                "connected": status.connected,
                "ready": status.ready,
                "faults": len(status.faults),
                "critical_faults": sum(1 for f in status.faults if f["level"] == "CRITICAL_FAULT"),
            }
            
            if not status.connected or driver_health["critical_faults"] > 0:
                all_healthy = False
            
            summary["drivers"][name] = driver_health
        
        summary["overall_health"] = "OK" if all_healthy else "DEGRADED"
        
        return summary

