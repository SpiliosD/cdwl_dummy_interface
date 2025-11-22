"""
Signal Processing Layer

Modular operator graph for deterministic Doppler signal processing:
- IQ calibration
- FFT Doppler spectrum estimation
- Pulse-pair estimator
- Doppler centroid estimation
- Noise floor estimation
- SNR/backscatter computation
- Multi-peak detection
- Alias detection
- QC mask construction
"""

from .operators import (
    IQCalibrationOperator,
    FFTOperator,
    DopplerEstimatorOperator,
    SNREstimatorOperator,
    QCMaskOperator,
)
from .processing_engine import ProcessingEngine
from .products import LOSVelocityProduct

__all__ = [
    "IQCalibrationOperator",
    "FFTOperator",
    "DopplerEstimatorOperator",
    "SNREstimatorOperator",
    "QCMaskOperator",
    "ProcessingEngine",
    "LOSVelocityProduct",
]

