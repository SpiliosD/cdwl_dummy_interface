"""
Wind Retrieval Layer

Supports multiple scan modes:
- DBS (Doppler Beam Swinging)
- VAD (Velocity Azimuth Display)
- RHI (Range Height Indicator)
- PPI (Plan Position Indicator)
- Stare
- Volumetric

Algorithms:
- Weighted least squares for u/v/w
- Fourier fitting for VAD
- Plane fitting for RHI/PPI
- Multi-beam alias unfolding
- Coordinate transforms
- Uncertainty propagation
- Turbulence metrics
"""

from .modes import (
    DBSRetrieval,
    VADRetrieval,
    RHIRetrieval,
    PPIRetrieval,
    StareRetrieval,
    VolumetricRetrieval,
)
from .products import WindProfileProduct, WindFieldProduct, UncertaintyProduct, TurbulenceProduct
from .coordinates import CoordinateTransform

__all__ = [
    "DBSRetrieval",
    "VADRetrieval",
    "RHIRetrieval",
    "PPIRetrieval",
    "StareRetrieval",
    "VolumetricRetrieval",
    "WindProfileProduct",
    "WindFieldProduct",
    "UncertaintyProduct",
    "TurbulenceProduct",
    "CoordinateTransform",
]

