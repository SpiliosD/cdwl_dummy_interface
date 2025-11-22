"""
Frame and Shot data models
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
import numpy as np


@dataclass
class Shot:
    """Single lidar shot with I/Q samples"""
    shot_id: str
    timestamp: datetime
    iq_samples: np.ndarray  # Shape: (num_samples, 2) for I and Q channels
    trigger_index: int
    prf_phase: float  # Phase within PRF period (0-1)
    metadata: dict = field(default_factory=dict)


@dataclass
class Frame:
    """
    Frame containing multiple shots with complete geometry and timing.
    
    Frames are the fundamental unit for processing and storage.
    They have deterministic boundaries for replay compatibility.
    """
    frame_id: str
    timestamp: datetime
    azimuth: float  # Degrees, 0-360
    elevation: float  # Degrees, -90 to 90
    shots: List[Shot]
    range_gates: np.ndarray  # Range gate centers in meters
    prf: float  # Pulse repetition frequency
    data_quality_flags: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    
    def get_num_gates(self) -> int:
        """Get number of range gates"""
        return len(self.range_gates)
    
    def get_num_shots(self) -> int:
        """Get number of shots in frame"""
        return len(self.shots)
    
    def has_dropped_data(self) -> bool:
        """Check if frame has dropped data"""
        return self.data_quality_flags.get("dropped_shots", False)
    
    def get_coverage(self) -> float:
        """Get data coverage fraction (0-1)"""
        expected_shots = self.metadata.get("expected_shots", len(self.shots))
        if expected_shots == 0:
            return 0.0
        return len(self.shots) / expected_shots

