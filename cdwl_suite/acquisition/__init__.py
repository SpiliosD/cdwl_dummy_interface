"""
Acquisition Layer

Converts raw DAQ samples into coherent Shots and Frames with:
- Timing alignment (PRF, triggers, PPS)
- Scan geometry attachment (az/el from periscope)
- Dropped data detection
- Deterministic Frame boundaries for replay
"""

from .frame import Frame, Shot
from .acquisition_engine import AcquisitionEngine

__all__ = ["Frame", "Shot", "AcquisitionEngine"]

