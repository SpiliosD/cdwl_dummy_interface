"""
Scan Scheduler

Executes ScanPlan deterministically with periscope control.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Callable
from datetime import datetime
import logging
import json
import hashlib

from ..drivers import PeriscopeDriver

logger = logging.getLogger(__name__)


@dataclass
class ScanStep:
    """Single scan step"""
    azimuth: float  # degrees
    elevation: float  # degrees
    dwell_time: float  # seconds
    step_id: str = ""


@dataclass
class ScanPlan:
    """
    Scan plan defining scan geometry and sequence.
    
    Supports:
    - Step-dwell scans
    - Continuous scans
    - Custom geometries
    """
    plan_id: str
    name: str
    scan_mode: str  # "DBS", "VAD", "RHI", "PPI", "STARE", "CUSTOM"
    steps: List[ScanStep] = field(default_factory=list)
    repeat: bool = False
    num_repeats: int = 1
    metadata: dict = field(default_factory=dict)
    
    def to_json(self) -> str:
        """Serialize to JSON"""
        return json.dumps({
            "plan_id": self.plan_id,
            "name": self.name,
            "scan_mode": self.scan_mode,
            "steps": [
                {
                    "azimuth": s.azimuth,
                    "elevation": s.elevation,
                    "dwell_time": s.dwell_time,
                    "step_id": s.step_id,
                }
                for s in self.steps
            ],
            "repeat": self.repeat,
            "num_repeats": self.num_repeats,
            "metadata": self.metadata,
        }, indent=2)
    
    @classmethod
    def from_json(cls, json_str: str) -> "ScanPlan":
        """Deserialize from JSON"""
        data = json.loads(json_str)
        steps = [ScanStep(**s) for s in data["steps"]]
        return cls(
            plan_id=data["plan_id"],
            name=data["name"],
            scan_mode=data["scan_mode"],
            steps=steps,
            repeat=data.get("repeat", False),
            num_repeats=data.get("num_repeats", 1),
            metadata=data.get("metadata", {}),
        )
    
    def get_hash(self) -> str:
        """Get hash for provenance"""
        return hashlib.sha256(self.to_json().encode()).hexdigest()[:16]


class ScanScheduler:
    """
    Scan scheduler that executes ScanPlan deterministically.
    
    Commands periscope driver via serial and supports:
    - Step-dwell scans
    - Continuous scans
    - Scan progress tracking
    """
    
    def __init__(self, periscope_driver: PeriscopeDriver):
        self.periscope_driver = periscope_driver
        self._current_plan: Optional[ScanPlan] = None
        self._current_step_index = 0
        self._current_repeat = 0
        self._running = False
        self._scan_start_time: Optional[datetime] = None
        self._step_start_time: Optional[datetime] = None
        self._progress_callbacks: List[Callable[[float], None]] = []
        
    def load_plan(self, plan: ScanPlan):
        """Load scan plan"""
        self._current_plan = plan
        self._current_step_index = 0
        self._current_repeat = 0
        logger.info(f"Loaded scan plan: {plan.name} ({plan.scan_mode})")
    
    def start(self):
        """Start scan execution"""
        if not self._current_plan:
            logger.error("No scan plan loaded")
            return False
        
        if not self.periscope_driver._running:
            logger.error("Periscope driver not running")
            return False
        
        self._running = True
        self._scan_start_time = datetime.now()
        self._current_step_index = 0
        self._current_repeat = 0
        logger.info(f"Started scan: {self._current_plan.name}")
        return True
    
    def stop(self):
        """Stop scan execution"""
        self._running = False
        logger.info("Scan stopped")
    
    def update(self):
        """
        Update scan scheduler (call periodically).
        
        Moves to next step when dwell time expires.
        """
        if not self._running or not self._current_plan:
            return
        
        if not self._step_start_time:
            # Start first step
            self._execute_current_step()
            return
        
        # Check if current step dwell time has expired
        elapsed = (datetime.now() - self._step_start_time).total_seconds()
        current_step = self._current_plan.steps[self._current_step_index]
        
        if elapsed >= current_step.dwell_time:
            # Move to next step
            self._current_step_index += 1
            
            if self._current_step_index >= len(self._current_plan.steps):
                # Completed one cycle
                self._current_repeat += 1
                
                if self._current_repeat >= self._current_plan.num_repeats and not self._current_plan.repeat:
                    # Scan complete
                    self._running = False
                    logger.info("Scan completed")
                    return
                
                # Start new cycle
                self._current_step_index = 0
            
            # Execute next step
            self._execute_current_step()
    
    def _execute_current_step(self):
        """Execute current scan step"""
        if not self._current_plan or self._current_step_index >= len(self._current_plan.steps):
            return
        
        step = self._current_plan.steps[self._current_step_index]
        
        # Command periscope to position
        success = self.periscope_driver.set_position(step.azimuth, step.elevation)
        
        if success:
            self._step_start_time = datetime.now()
            logger.debug(f"Scan step {self._current_step_index + 1}/{len(self._current_plan.steps)}: "
                        f"az={step.azimuth:.1f}°, el={step.elevation:.1f}°")
        else:
            logger.error(f"Failed to set periscope position for step {self._current_step_index}")
    
    def get_progress(self) -> float:
        """Get scan progress (0-1)"""
        if not self._current_plan or not self._running:
            return 0.0
        
        total_steps = len(self._current_plan.steps) * self._current_plan.num_repeats
        completed_steps = self._current_repeat * len(self._current_plan.steps) + self._current_step_index
        
        return completed_steps / total_steps if total_steps > 0 else 0.0
    
    def get_current_pointing(self) -> Optional[tuple[float, float]]:
        """Get current azimuth and elevation"""
        return self.periscope_driver.get_position()
    
    def register_progress_callback(self, callback: Callable[[float], None]):
        """Register callback for scan progress updates"""
        self._progress_callbacks.append(callback)

