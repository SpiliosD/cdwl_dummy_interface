"""
Coordinate transformation utilities

Transforms between:
- Optical (beam) coordinates
- Instrument coordinates
- Platform coordinates
- Earth (ENU) coordinates
"""

import numpy as np
from typing import Tuple
import math


class CoordinateTransform:
    """
    Coordinate transformation system.
    
    Handles:
    - Boresight calibration (az/el offsets)
    - Optical to instrument transform
    - Instrument to platform transform
    - Platform to ENU transform
    """
    
    def __init__(
        self,
        azimuth_offset: float = 0.0,
        elevation_offset: float = 0.0,
        platform_heading: float = 0.0,
        platform_pitch: float = 0.0,
        platform_roll: float = 0.0,
        platform_latitude: float = 0.0,
        platform_longitude: float = 0.0,
        platform_altitude: float = 0.0,
    ):
        self.azimuth_offset = azimuth_offset
        self.elevation_offset = elevation_offset
        self.platform_heading = platform_heading
        self.platform_pitch = platform_pitch
        self.platform_roll = platform_roll
        self.platform_latitude = platform_latitude
        self.platform_longitude = platform_longitude
        self.platform_altitude = platform_altitude
    
    def optical_to_instrument(self, azimuth: float, elevation: float) -> Tuple[float, float]:
        """
        Transform from optical (beam) coordinates to instrument coordinates.
        
        Applies boresight calibration offsets.
        
        Args:
            azimuth: Optical azimuth in degrees
            elevation: Optical elevation in degrees
            
        Returns:
            Tuple of (instrument_azimuth, instrument_elevation)
        """
        inst_az = azimuth + self.azimuth_offset
        inst_el = elevation + self.elevation_offset
        return inst_az, inst_el
    
    def instrument_to_platform(self, azimuth: float, elevation: float) -> Tuple[float, float]:
        """
        Transform from instrument coordinates to platform coordinates.
        
        Args:
            azimuth: Instrument azimuth in degrees
            elevation: Instrument elevation in degrees
            
        Returns:
            Tuple of (platform_azimuth, platform_elevation)
        """
        # For now, assume instrument and platform are aligned
        # In a full implementation, would apply platform orientation
        return azimuth, elevation
    
    def platform_to_enu(self, azimuth: float, elevation: float, range: float) -> Tuple[float, float, float]:
        """
        Transform from platform coordinates to ENU (East-North-Up).
        
        Args:
            azimuth: Platform azimuth in degrees (0 = north, 90 = east)
            elevation: Platform elevation in degrees
            range: Range in meters
            
        Returns:
            Tuple of (east, north, up) in meters
        """
        # Convert to radians
        az_rad = np.deg2rad(azimuth)
        el_rad = np.deg2rad(elevation)
        
        # Spherical to Cartesian
        east = range * np.cos(el_rad) * np.sin(az_rad)
        north = range * np.cos(el_rad) * np.cos(az_rad)
        up = range * np.sin(el_rad)
        
        return east, north, up
    
    def los_to_enu_direction(self, azimuth: float, elevation: float) -> Tuple[float, float, float]:
        """
        Get unit direction vector in ENU coordinates for a LOS direction.
        
        Args:
            azimuth: Azimuth in degrees
            elevation: Elevation in degrees
            
        Returns:
            Unit direction vector (east, north, up)
        """
        # Apply boresight calibration
        inst_az, inst_el = self.optical_to_instrument(azimuth, elevation)
        
        # Convert to platform coordinates
        plat_az, plat_el = self.instrument_to_platform(inst_az, inst_el)
        
        # Get ENU direction (unit vector)
        east, north, up = self.platform_to_enu(plat_az, plat_el, 1.0)
        
        # Normalize
        norm = np.sqrt(east**2 + north**2 + up**2)
        if norm > 0:
            east /= norm
            north /= norm
            up /= norm
        
        return east, north, up

