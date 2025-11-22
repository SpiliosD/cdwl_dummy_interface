"""
Signal processing operators

Each operator is deterministic and reports version hash for provenance.
"""

import numpy as np
from scipy import signal, fft
from typing import Dict, Any, Optional
import hashlib
import json
import logging

from ..acquisition import Frame, Shot
from .products import LOSVelocityProduct

logger = logging.getLogger(__name__)


class BaseOperator:
    """Base class for all processing operators"""
    
    def __init__(self, name: str, parameters: Dict[str, Any]):
        self.name = name
        self.parameters = parameters
        self._version_hash = self._compute_version_hash()
    
    def _compute_version_hash(self) -> str:
        """Compute version hash from class name and parameters"""
        params_str = json.dumps(self.parameters, sort_keys=True)
        return hashlib.sha256(f"{self.__class__.__name__}:{params_str}".encode()).hexdigest()[:16]
    
    def get_version_hash(self) -> str:
        """Get operator version hash for provenance"""
        return self._version_hash
    
    def process(self, data: Any) -> Any:
        """Process data (to be implemented by subclasses)"""
        raise NotImplementedError


class IQCalibrationOperator(BaseOperator):
    """
    IQ calibration operator.
    
    Applies phase and amplitude corrections to I/Q samples.
    """
    
    def __init__(self, parameters: Optional[Dict[str, Any]] = None):
        params = parameters or {}
        super().__init__("iq_calibration", params)
        
        # Calibration coefficients
        self.phase_correction = np.array(params.get("phase_correction", []))
        self.amplitude_correction = np.array(params.get("amplitude_correction", []))
        
    def process(self, iq_samples: np.ndarray) -> np.ndarray:
        """
        Apply IQ calibration to samples.
        
        Args:
            iq_samples: Array of shape (num_samples, 2) for I and Q
            
        Returns:
            Calibrated I/Q samples
        """
        if len(iq_samples.shape) != 2 or iq_samples.shape[1] != 2:
            raise ValueError("IQ samples must have shape (N, 2)")
        
        calibrated = iq_samples.copy()
        
        # Apply amplitude correction if provided
        if len(self.amplitude_correction) > 0:
            if len(self.amplitude_correction) == 2:
                calibrated[:, 0] *= self.amplitude_correction[0]
                calibrated[:, 1] *= self.amplitude_correction[1]
        
        # Apply phase correction if provided
        if len(self.phase_correction) > 0:
            # Phase correction rotates I/Q plane
            phase = self.phase_correction[0] if len(self.phase_correction) == 1 else 0.0
            cos_phase = np.cos(phase)
            sin_phase = np.sin(phase)
            i_corrected = calibrated[:, 0] * cos_phase - calibrated[:, 1] * sin_phase
            q_corrected = calibrated[:, 0] * sin_phase + calibrated[:, 1] * cos_phase
            calibrated[:, 0] = i_corrected
            calibrated[:, 1] = q_corrected
        
        return calibrated


class FFTOperator(BaseOperator):
    """
    FFT operator for Doppler spectrum estimation.
    
    Computes power spectrum from I/Q samples.
    """
    
    def __init__(self, parameters: Optional[Dict[str, Any]] = None):
        params = parameters or {}
        super().__init__("fft", params)
        
        self.window = params.get("window", "hann")
        self.zero_padding = params.get("zero_padding", 1)  # Factor
        
    def process(self, iq_samples: np.ndarray, sample_rate: float) -> tuple[np.ndarray, np.ndarray]:
        """
        Compute power spectrum from I/Q samples.
        
        Args:
            iq_samples: Array of shape (num_samples, 2)
            sample_rate: Sampling rate in Hz
            
        Returns:
            Tuple of (frequencies, power_spectrum)
        """
        # Form complex signal
        complex_signal = iq_samples[:, 0] + 1j * iq_samples[:, 1]
        
        # Apply window
        if self.window == "hann":
            window = np.hanning(len(complex_signal))
        elif self.window == "hamming":
            window = np.hamming(len(complex_signal))
        elif self.window == "blackman":
            window = np.blackman(len(complex_signal))
        else:
            window = np.ones(len(complex_signal))
        
        windowed = complex_signal * window
        
        # Zero padding
        n_fft = int(len(windowed) * self.zero_padding)
        
        # Compute FFT
        spectrum = fft.fft(windowed, n=n_fft)
        power_spectrum = np.abs(spectrum) ** 2
        
        # Frequency axis
        frequencies = fft.fftfreq(n_fft, 1.0 / sample_rate)
        
        # Shift to center zero frequency
        power_spectrum = np.fft.fftshift(power_spectrum)
        frequencies = np.fft.fftshift(frequencies)
        
        return frequencies, power_spectrum


class DopplerEstimatorOperator(BaseOperator):
    """
    Doppler centroid estimation operator.
    
    Estimates Doppler shift using spectral mean or parametric fit.
    """
    
    def __init__(self, parameters: Optional[Dict[str, Any]] = None):
        params = parameters or {}
        super().__init__("doppler_estimator", params)
        
        self.method = params.get("method", "spectral_mean")  # "spectral_mean" or "peak_fit"
        self.wavelength = params.get("wavelength", 1.5e-6)  # meters (typical for 2um lidar)
        
    def process(self, frequencies: np.ndarray, power_spectrum: np.ndarray) -> tuple[float, float]:
        """
        Estimate Doppler centroid frequency.
        
        Args:
            frequencies: Frequency axis in Hz
            power_spectrum: Power spectrum
            
        Returns:
            Tuple of (doppler_frequency_hz, los_velocity_ms)
        """
        # Normalize spectrum
        total_power = np.sum(power_spectrum)
        if total_power == 0:
            return 0.0, 0.0
        
        normalized = power_spectrum / total_power
        
        if self.method == "spectral_mean":
            # Weighted mean frequency
            doppler_freq = np.sum(frequencies * normalized)
            
        elif self.method == "peak_fit":
            # Find peak and fit Gaussian
            peak_idx = np.argmax(power_spectrum)
            peak_freq = frequencies[peak_idx]
            
            # Simple estimate: use peak frequency
            # In a full implementation, would fit Gaussian/Lorentzian
            doppler_freq = peak_freq
            
        else:
            raise ValueError(f"Unknown method: {self.method}")
        
        # Convert frequency to velocity: v = f * lambda / 2
        los_velocity = doppler_freq * self.wavelength / 2.0
        
        return doppler_freq, los_velocity


class SNREstimatorOperator(BaseOperator):
    """
    SNR and backscatter estimation operator.
    """
    
    def __init__(self, parameters: Optional[Dict[str, Any]] = None):
        params = parameters or {}
        super().__init__("snr_estimator", params)
        
        self.noise_percentile = params.get("noise_percentile", 10.0)  # Percentile for noise floor
        
    def process(
        self,
        power_spectrum: np.ndarray,
        frequencies: np.ndarray,
        doppler_freq: float,
    ) -> tuple[float, float, float]:
        """
        Estimate SNR, backscatter, and noise floor.
        
        Args:
            power_spectrum: Power spectrum
            frequencies: Frequency axis
            doppler_freq: Doppler frequency estimate
            
        Returns:
            Tuple of (snr_db, backscatter, noise_floor_db)
        """
        # Estimate noise floor from low-power regions
        sorted_power = np.sort(power_spectrum)
        noise_power = np.percentile(sorted_power, self.noise_percentile)
        noise_floor_db = 10 * np.log10(noise_power + 1e-10)
        
        # Signal power around Doppler frequency
        freq_window = 100.0  # Hz
        signal_mask = np.abs(frequencies - doppler_freq) < freq_window
        signal_power = np.sum(power_spectrum[signal_mask])
        signal_power_db = 10 * np.log10(signal_power + 1e-10)
        
        # SNR
        snr_db = signal_power_db - noise_floor_db
        
        # Backscatter (proportional to signal power)
        backscatter = signal_power
        
        return snr_db, backscatter, noise_floor_db


class QCMaskOperator(BaseOperator):
    """
    QC mask construction operator.
    
    Creates quality control masks based on SNR, signal strength, etc.
    """
    
    def __init__(self, parameters: Optional[Dict[str, Any]] = None):
        params = parameters or {}
        super().__init__("qc_mask", params)
        
        self.min_snr_db = params.get("min_snr_db", 3.0)
        self.min_backscatter = params.get("min_backscatter", 0.0)
        self.max_velocity = params.get("max_velocity", 100.0)  # m/s
        
    def process(
        self,
        los_velocity: float,
        snr_db: float,
        backscatter: float,
        uncertainty: float,
    ) -> tuple[np.ndarray, str]:
        """
        Create QC mask.
        
        Args:
            los_velocity: LOS velocity estimate
            snr_db: SNR in dB
            backscatter: Backscatter value
            uncertainty: Velocity uncertainty
            
        Returns:
            Tuple of (qc_mask, reason)
        """
        # Single-element mask for this gate
        qc_mask = np.array([True])
        reasons = []
        
        # Check SNR
        if snr_db < self.min_snr_db:
            qc_mask[0] = False
            reasons.append(f"SNR too low ({snr_db:.1f} < {self.min_snr_db:.1f} dB)")
        
        # Check backscatter
        if backscatter < self.min_backscatter:
            qc_mask[0] = False
            reasons.append(f"Backscatter too low ({backscatter:.3f} < {self.min_backscatter:.3f})")
        
        # Check velocity range
        if abs(los_velocity) > self.max_velocity:
            qc_mask[0] = False
            reasons.append(f"Velocity out of range ({los_velocity:.1f} > {self.max_velocity:.1f} m/s)")
        
        # Check uncertainty
        if uncertainty > abs(los_velocity) * 0.5:  # Uncertainty > 50% of velocity
            qc_mask[0] = False
            reasons.append(f"Uncertainty too high ({uncertainty:.2f} m/s)")
        
        reason = "; ".join(reasons) if reasons else "OK"
        
        return qc_mask, reason

