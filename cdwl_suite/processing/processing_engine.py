"""
Processing Engine

Orchestrates signal processing operators to convert Frames into LOSVelocityProducts.
"""

import numpy as np
from typing import List, Callable, Optional
import logging

from ..acquisition import Frame
from .operators import (
    IQCalibrationOperator,
    FFTOperator,
    DopplerEstimatorOperator,
    SNREstimatorOperator,
    QCMaskOperator,
)
from .products import LOSVelocityProduct

logger = logging.getLogger(__name__)


class ProcessingEngine:
    """
    Processing engine that applies operator graph to Frames.
    
    Creates deterministic processing pipeline:
    Frame -> IQ Calibration -> FFT -> Doppler Estimation -> SNR Estimation -> QC
    """
    
    def __init__(
        self,
        iq_calibration: Optional[IQCalibrationOperator] = None,
        fft_op: Optional[FFTOperator] = None,
        doppler_estimator: Optional[DopplerEstimatorOperator] = None,
        snr_estimator: Optional[SNREstimatorOperator] = None,
        qc_mask: Optional[QCMaskOperator] = None,
    ):
        # Default operators
        self.iq_calibration = iq_calibration or IQCalibrationOperator()
        self.fft_op = fft_op or FFTOperator()
        self.doppler_estimator = doppler_estimator or DopplerEstimatorOperator()
        self.snr_estimator = snr_estimator or SNREstimatorOperator()
        self.qc_mask = qc_mask or QCMaskOperator()
        
        # Callbacks
        self._product_callbacks: List[Callable[[List[LOSVelocityProduct]], None]] = []
        
    def process_frame(self, frame: Frame) -> List[LOSVelocityProduct]:
        """
        Process a Frame into LOSVelocityProducts.
        
        Args:
            frame: Input Frame
            
        Returns:
            List of LOSVelocityProduct objects (one per range gate)
        """
        products = []
        
        # Process each range gate
        for gate_idx, range_gate in enumerate(frame.range_gates):
            gate_id = f"gate_{gate_idx:04d}"
            
            # Accumulate shots for this gate
            gate_samples = self._extract_gate_samples(frame, gate_idx)
            
            if gate_samples is None or len(gate_samples) == 0:
                # Create invalid product
                product = LOSVelocityProduct(
                    gate_id=gate_id,
                    range=range_gate,
                    los_velocity=0.0,
                    snr=-np.inf,
                    backscatter=0.0,
                    uncertainty=np.inf,
                    qc_mask=np.array([False]),
                    qc_reason="No data",
                    operator_hash=self._get_operator_hash(),
                )
                products.append(product)
                continue
            
            # Process gate through operator chain
            product = self._process_gate(gate_id, range_gate, gate_samples, frame)
            products.append(product)
        
        # Emit products
        self._emit_products(products)
        
        return products
    
    def _extract_gate_samples(self, frame: Frame, gate_idx: int) -> Optional[np.ndarray]:
        """
        Extract I/Q samples for a specific range gate from all shots.
        
        Args:
            frame: Input frame
            gate_idx: Range gate index
            
        Returns:
            Array of I/Q samples or None
        """
        if not frame.shots:
            return None
        
        # Calculate sample indices for this range gate
        # Assuming constant sample rate across shots
        sample_rate = frame.shots[0].metadata.get("sample_rate", 100e6)
        range_gate = frame.range_gates[gate_idx]
        range_gate_size = frame.metadata.get("range_gate_size", 30.0)
        
        # Time to range gate (round-trip)
        time_to_gate = 2 * range_gate / 3e8
        time_gate_size = 2 * range_gate_size / 3e8
        
        # Sample indices
        start_sample = int(time_to_gate * sample_rate)
        end_sample = int((time_to_gate + time_gate_size) * sample_rate)
        
        # Accumulate samples from all shots
        gate_samples_list = []
        for shot in frame.shots:
            if len(shot.iq_samples) > end_sample:
                gate_samples = shot.iq_samples[start_sample:end_sample]
                gate_samples_list.append(gate_samples)
        
        if not gate_samples_list:
            return None
        
        # Average across shots (coherent or incoherent)
        # For now, simple incoherent average
        gate_samples = np.mean(gate_samples_list, axis=0)
        
        return gate_samples
    
    def _process_gate(
        self,
        gate_id: str,
        range_gate: float,
        iq_samples: np.ndarray,
        frame: Frame,
    ) -> LOSVelocityProduct:
        """
        Process a single gate through the operator chain.
        
        Args:
            gate_id: Gate identifier
            range_gate: Range gate center in meters
            iq_samples: I/Q samples for this gate
            frame: Source frame (for metadata)
            
        Returns:
            LOSVelocityProduct
        """
        # Get sample rate
        sample_rate = frame.shots[0].metadata.get("sample_rate", 100e6) if frame.shots else 100e6
        
        # 1. IQ Calibration
        calibrated = self.iq_calibration.process(iq_samples)
        
        # 2. FFT
        frequencies, power_spectrum = self.fft_op.process(calibrated, sample_rate)
        
        # 3. Doppler Estimation
        doppler_freq, los_velocity = self.doppler_estimator.process(frequencies, power_spectrum)
        
        # 4. SNR Estimation
        snr_db, backscatter, noise_floor = self.snr_estimator.process(
            power_spectrum, frequencies, doppler_freq
        )
        
        # 5. Uncertainty estimation (simplified)
        # In a full implementation, this would use covariance propagation
        uncertainty = self._estimate_uncertainty(power_spectrum, frequencies, doppler_freq)
        
        # 6. QC Mask
        qc_mask, qc_reason = self.qc_mask.process(los_velocity, snr_db, backscatter, uncertainty)
        
        # Create product
        product = LOSVelocityProduct(
            gate_id=gate_id,
            range=range_gate,
            los_velocity=los_velocity,
            snr=snr_db,
            backscatter=backscatter,
            uncertainty=uncertainty,
            qc_mask=qc_mask,
            qc_reason=qc_reason,
            spectrum=power_spectrum,
            frequencies=frequencies,
            doppler_centroid=doppler_freq,
            noise_floor=noise_floor,
            operator_hash=self._get_operator_hash(),
            parameters={
                "iq_calibration": self.iq_calibration.get_version_hash(),
                "fft": self.fft_op.get_version_hash(),
                "doppler_estimator": self.doppler_estimator.get_version_hash(),
                "snr_estimator": self.snr_estimator.get_version_hash(),
                "qc_mask": self.qc_mask.get_version_hash(),
            },
        )
        
        return product
    
    def _estimate_uncertainty(
        self,
        power_spectrum: np.ndarray,
        frequencies: np.ndarray,
        doppler_freq: float,
    ) -> float:
        """
        Estimate velocity uncertainty from spectrum.
        
        Simplified implementation - in full system would use proper error propagation.
        """
        # Find width of peak around Doppler frequency
        peak_power = np.max(power_spectrum)
        half_power = peak_power / 2.0
        
        # Find -3dB width
        mask = power_spectrum > half_power
        if np.any(mask):
            width_hz = np.max(frequencies[mask]) - np.min(frequencies[mask])
        else:
            width_hz = np.max(frequencies) - np.min(frequencies)
        
        # Convert to velocity uncertainty
        wavelength = self.doppler_estimator.wavelength
        uncertainty = width_hz * wavelength / 2.0
        
        return uncertainty
    
    def _get_operator_hash(self) -> str:
        """Get combined operator hash for provenance"""
        import hashlib
        hashes = [
            self.iq_calibration.get_version_hash(),
            self.fft_op.get_version_hash(),
            self.doppler_estimator.get_version_hash(),
            self.snr_estimator.get_version_hash(),
            self.qc_mask.get_version_hash(),
        ]
        combined = ":".join(hashes)
        return hashlib.sha256(combined.encode()).hexdigest()[:16]
    
    def register_product_callback(self, callback: Callable[[List[LOSVelocityProduct]], None]):
        """Register callback for processed products"""
        self._product_callbacks.append(callback)
    
    def unregister_product_callback(self, callback: Callable[[List[LOSVelocityProduct]], None]):
        """Unregister product callback"""
        if callback in self._product_callbacks:
            self._product_callbacks.remove(callback)
    
    def _emit_products(self, products: List[LOSVelocityProduct]):
        """Emit products to all registered callbacks"""
        for callback in self._product_callbacks:
            try:
                callback(products)
            except Exception as e:
                logger.error(f"Product callback error: {e}")

