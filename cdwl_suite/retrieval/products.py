"""
Wind retrieval products
"""

from dataclasses import dataclass, field
from typing import Optional
import numpy as np


@dataclass
class WindProfileProduct:
    """Wind profile at a single altitude"""
    altitude: float  # m AGL
    u: float  # m/s, eastward
    v: float  # m/s, northward
    w: float  # m/s, upward
    speed: float  # m/s
    direction: float  # degrees, meteorological convention (0 = north, 90 = east)
    uncertainty: "UncertaintyProduct"
    qc_mask: np.ndarray
    num_beams: int
    retrieval_method: str = ""
    provenance: dict = field(default_factory=dict)


@dataclass
class WindFieldProduct:
    """Wind field at a single spatial location"""
    position: tuple[float, float, float]  # (east, north, up) in meters
    u: float
    v: float
    w: float
    speed: float
    direction: float
    uncertainty: "UncertaintyProduct"
    qc_mask: np.ndarray
    retrieval_method: str = ""
    provenance: dict = field(default_factory=dict)


@dataclass
class UncertaintyProduct:
    """Uncertainty information"""
    u_uncertainty: float  # m/s
    v_uncertainty: float  # m/s
    w_uncertainty: float  # m/s
    covariance_matrix: np.ndarray  # 3x3 covariance matrix
    confidence_interval_95: tuple[float, float, float]  # (u, v, w) confidence intervals


@dataclass
class TurbulenceProduct:
    """Turbulence metrics"""
    sigma_u: float  # m/s
    sigma_v: float  # m/s
    sigma_w: float  # m/s
    tke_proxy: float  # m²/s² (Turbulent Kinetic Energy proxy)
    edr_proxy: float  # m²/s³ (Eddy Dissipation Rate proxy)
    altitude: float  # m AGL
    time_window: float  # seconds

