"""
Signal processing products
"""

from dataclasses import dataclass, field
from typing import Optional
import numpy as np


@dataclass
class LOSVelocityProduct:
    """
    Line-of-sight velocity product for a single range gate.
    
    Contains:
    - LOS velocity estimate
    - SNR and backscatter
    - Uncertainty
    - QC mask
    - Optional spectral diagnostics
    """
    gate_id: str
    range: float  # meters
    los_velocity: float  # m/s
    snr: float  # dB
    backscatter: float  # arbitrary units
    uncertainty: float  # m/s
    qc_mask: np.ndarray  # Boolean array, True = good data
    qc_reason: str = ""
    
    # Optional spectral data
    spectrum: Optional[np.ndarray] = None  # Power spectrum
    frequencies: Optional[np.ndarray] = None  # Hz
    doppler_centroid: Optional[float] = None  # Hz
    noise_floor: Optional[float] = None  # dB
    
    # Multi-peak information
    peaks: list = field(default_factory=list)  # List of (frequency, power) tuples
    alias_flag: bool = False
    
    # Provenance
    operator_hash: str = ""
    parameters: dict = field(default_factory=dict)
    
    def is_valid(self) -> bool:
        """Check if product passes QC"""
        return np.all(self.qc_mask) if len(self.qc_mask) > 0 else False

