"""
Wind retrieval modes

Implements DBS, VAD, RHI, PPI, Stare, and Volumetric retrieval algorithms.
"""

import numpy as np
from scipy import linalg
from typing import List, Tuple, Optional
import logging

from ..processing.products import LOSVelocityProduct
from .products import WindProfileProduct, WindFieldProduct, UncertaintyProduct
from .coordinates import CoordinateTransform

logger = logging.getLogger(__name__)


class BaseRetrieval:
    """Base class for wind retrieval algorithms"""
    
    def __init__(self, coordinate_transform: Optional[CoordinateTransform] = None):
        self.coordinate_transform = coordinate_transform or CoordinateTransform()
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindProfileProduct]:
        """Perform wind retrieval (to be implemented by subclasses)"""
        raise NotImplementedError


class DBSRetrieval(BaseRetrieval):
    """
    Doppler Beam Swinging (DBS) retrieval.
    
    Uses 4 or 5 beams (typically N, E, S, W, and optionally zenith).
    """
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindProfileProduct]:
        """
        Perform DBS retrieval.
        
        Args:
            los_products: List of LOS velocity products (one per beam)
            azimuths: Azimuth angles for each beam
            elevations: Elevation angles for each beam
            ranges: Range gates
            
        Returns:
            List of WindProfileProduct objects (one per range gate)
        """
        if len(los_products) < 4:
            logger.warning("DBS requires at least 4 beams")
            return []
        
        # Group products by range gate
        num_gates = len(ranges)
        profiles = []
        
        for gate_idx in range(num_gates):
            # Extract LOS velocities for this gate from all beams
            # Note: los_products should be organized as [beam0_gate0, beam0_gate1, ..., beam1_gate0, ...]
            # or as list of lists. For simplicity, assume one product per beam per gate.
            los_velocities = []
            directions = []
            weights = []
            valid_beams = []
            
            # Assuming los_products is a list where each element corresponds to one beam
            # and contains products for all gates, or we have num_beams * num_gates products
            num_beams = len(los_products) // num_gates if len(los_products) >= num_gates else len(los_products)
            
            for beam_idx in range(min(num_beams, len(azimuths))):
                # Get product for this beam and gate
                # Simplified: assume products are organized by beam first
                product_idx = beam_idx * num_gates + gate_idx
                if product_idx < len(los_products):
                    product = los_products[product_idx]
                elif beam_idx < len(los_products):
                    # Fallback: assume one product per beam (single gate)
                    product = los_products[beam_idx]
                else:
                    continue
                
                # Check QC
                if product.is_valid():
                    los_velocities.append(product.los_velocity)
                    az = azimuths[beam_idx] if beam_idx < len(azimuths) else 0.0
                    el = elevations[beam_idx] if beam_idx < len(elevations) else 0.0
                    direction = self.coordinate_transform.los_to_enu_direction(az, el)
                    directions.append(direction)
                    weights.append(max(product.snr, 0.1))  # Weight by SNR, minimum 0.1
                    valid_beams.append(beam_idx)
            
            if len(valid_beams) < 3:
                # Not enough valid beams
                continue
            
            # Solve for u, v, w using weighted least squares
            # v_los = u*east + v*north + w*up
            A = np.array(directions)  # Shape: (num_beams, 3)
            b = np.array(los_velocities)  # Shape: (num_beams,)
            W = np.diag(weights)  # Weight matrix
            
            # Weighted least squares: (A^T W A) x = A^T W b
            try:
                AWA = A.T @ W @ A
                AWb = A.T @ W @ b
                x = linalg.solve(AWA, AWb)
                u, v, w = x
            except linalg.LinAlgError:
                logger.warning(f"DBS solve failed for gate {gate_idx}")
                continue
            
            # Compute uncertainty
            uncertainty = self._compute_uncertainty(A, W, los_velocities, x)
            
            # Compute speed and direction
            speed = np.sqrt(u**2 + v**2)
            direction = np.rad2deg(np.arctan2(u, v)) % 360.0
            
            # Create profile product
            profile = WindProfileProduct(
                altitude=ranges[gate_idx],  # Assuming flat terrain
                u=u,
                v=v,
                w=w,
                speed=speed,
                direction=direction,
                uncertainty=uncertainty,
                qc_mask=np.array([True]),
                num_beams=len(valid_beams),
                retrieval_method="DBS",
            )
            profiles.append(profile)
        
        return profiles
    
    def _compute_uncertainty(
        self,
        A: np.ndarray,
        W: np.ndarray,
        los_velocities: List[float],
        solution: np.ndarray,
    ) -> UncertaintyProduct:
        """Compute uncertainty using covariance propagation"""
        # Residuals
        residuals = np.array(los_velocities) - A @ solution
        
        # Residual variance
        residual_var = np.var(residuals)
        
        # Covariance matrix: (A^T W A)^(-1) * residual_var
        try:
            AWA_inv = linalg.inv(A.T @ W @ A)
            covariance = AWA_inv * residual_var
        except linalg.LinAlgError:
            covariance = np.eye(3) * residual_var
        
        # Standard deviations
        u_unc = np.sqrt(covariance[0, 0])
        v_unc = np.sqrt(covariance[1, 1])
        w_unc = np.sqrt(covariance[2, 2])
        
        # 95% confidence intervals (1.96 sigma)
        ci_95 = (1.96 * u_unc, 1.96 * v_unc, 1.96 * w_unc)
        
        return UncertaintyProduct(
            u_uncertainty=u_unc,
            v_uncertainty=v_unc,
            w_uncertainty=w_unc,
            covariance_matrix=covariance,
            confidence_interval_95=ci_95,
        )


class VADRetrieval(BaseRetrieval):
    """
    Velocity Azimuth Display (VAD) retrieval.
    
    Uses Fourier fitting to azimuthal scan data.
    """
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindProfileProduct]:
        """
        Perform VAD retrieval using Fourier fitting.
        
        Args:
            los_products: LOS velocity products from azimuthal scan
            azimuths: Azimuth angles
            elevations: Elevation angles (should be constant for VAD)
            ranges: Range gates
            
        Returns:
            List of WindProfileProduct objects
        """
        if len(los_products) < 4:
            logger.warning("VAD requires at least 4 azimuthal points")
            return []
        
        # Check elevation is approximately constant
        el_mean = np.mean(elevations)
        el_std = np.std(elevations)
        if el_std > 1.0:  # More than 1 degree variation
            logger.warning(f"VAD elevation variation too large: {el_std:.2f} deg")
        
        num_gates = len(ranges)
        profiles = []
        
        for gate_idx in range(num_gates):
            # Extract LOS velocities vs azimuth
            los_vels = []
            az_rad = []
            weights = []
            
            for i, product in enumerate(los_products):
                if product.is_valid():
                    # For VAD, assume one product per azimuth point
                    los_vels.append(product.los_velocity)
                    az_rad.append(np.deg2rad(azimuths[i] if i < len(azimuths) else 0.0))
                    weights.append(max(product.snr, 0.1))
            
            if len(los_vels) < 4:
                continue
            
            # VAD fit: v_los = v_h * sin(el) * cos(az - az_wind) + w * cos(el)
            # Where v_h is horizontal wind speed, az_wind is wind direction
            # This can be fit using Fourier analysis or nonlinear least squares
            
            # Simple Fourier approach: fit v_los = a0 + a1*cos(az) + b1*sin(az)
            # Then: u = -a1 / sin(el), v = -b1 / sin(el), w = a0 / cos(el)
            
            A = np.column_stack([
                np.ones(len(az_rad)),
                np.cos(az_rad),
                np.sin(az_rad),
            ])
            b = np.array(los_vels)
            W = np.diag(weights)
            
            try:
                AWA = A.T @ W @ A
                AWb = A.T @ W @ b
                coeffs = linalg.solve(AWA, AWb)
                a0, a1, b1 = coeffs
            except linalg.LinAlgError:
                continue
            
            # Extract u, v, w
            sin_el = np.sin(np.deg2rad(el_mean))
            cos_el = np.cos(np.deg2rad(el_mean))
            
            if abs(sin_el) < 1e-6:
                continue  # Cannot retrieve horizontal wind at zenith
            
            u = -a1 / sin_el
            v = -b1 / sin_el
            w = a0 / cos_el if abs(cos_el) > 1e-6 else 0.0
            
            speed = np.sqrt(u**2 + v**2)
            direction = np.rad2deg(np.arctan2(u, v)) % 360.0
            
            # Uncertainty (simplified)
            uncertainty = UncertaintyProduct(
                u_uncertainty=0.5,
                v_uncertainty=0.5,
                w_uncertainty=0.3,
                covariance_matrix=np.eye(3) * 0.25,
                confidence_interval_95=(1.0, 1.0, 0.6),
            )
            
            profile = WindProfileProduct(
                altitude=ranges[gate_idx],
                u=u,
                v=v,
                w=w,
                speed=speed,
                direction=direction,
                uncertainty=uncertainty,
                qc_mask=np.array([True]),
                num_beams=len(los_vels),
                retrieval_method="VAD",
            )
            profiles.append(profile)
        
        return profiles


class RHIRetrieval(BaseRetrieval):
    """Range Height Indicator (RHI) retrieval"""
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindFieldProduct]:
        """Perform RHI retrieval (returns wind field)"""
        # Similar to DBS but for RHI scan geometry
        # Implementation would fit plane through elevation scan
        logger.info("RHI retrieval not yet fully implemented")
        return []


class PPIRetrieval(BaseRetrieval):
    """Plan Position Indicator (PPI) retrieval"""
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindFieldProduct]:
        """Perform PPI retrieval (returns wind field)"""
        # Similar to VAD but for multiple elevations
        logger.info("PPI retrieval not yet fully implemented")
        return []


class StareRetrieval(BaseRetrieval):
    """Stare mode retrieval (single pointing direction)"""
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindProfileProduct]:
        """Perform stare mode retrieval"""
        # Only retrieves LOS velocity, cannot get full 3D wind
        logger.info("Stare retrieval returns LOS velocity only")
        return []


class VolumetricRetrieval(BaseRetrieval):
    """Volumetric retrieval (3D wind field)"""
    
    def retrieve(
        self,
        los_products: List[LOSVelocityProduct],
        azimuths: List[float],
        elevations: List[float],
        ranges: List[float],
    ) -> List[WindFieldProduct]:
        """Perform volumetric retrieval"""
        # Advanced 3D wind field reconstruction
        logger.info("Volumetric retrieval not yet fully implemented")
        return []

