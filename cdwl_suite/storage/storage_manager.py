"""
Storage Manager

Handles storage of all data products with provenance.
"""

import zarr
import numpy as np
from typing import Optional, Dict, Any
from datetime import datetime
import json
import logging
import os

from ..acquisition import Frame
from ..processing.products import LOSVelocityProduct
from ..retrieval.products import WindProfileProduct, WindFieldProduct

logger = logging.getLogger(__name__)


class StorageManager:
    """
    Storage manager for scientific data.
    
    Uses Zarr for chunked, per-frame storage enabling deterministic replay.
    """
    
    def __init__(self, storage_path: str = "data"):
        self.storage_path = storage_path
        os.makedirs(storage_path, exist_ok=True)
        self._current_run_group: Optional[zarr.Group] = None
        self._run_id: Optional[str] = None
    
    def create_run_storage(self, run_id: str, metadata: Dict[str, Any]) -> bool:
        """
        Create storage for a new run.
        
        Args:
            run_id: Run identifier
            metadata: Run metadata
            
        Returns:
            True if successful
        """
        try:
            run_path = os.path.join(self.storage_path, run_id)
            os.makedirs(run_path, exist_ok=True)
            
            # Create Zarr group for run
            store = zarr.DirectoryStore(run_path)
            root = zarr.group(store=store)
            
            # Store metadata
            root.attrs["run_id"] = run_id
            root.attrs["metadata"] = json.dumps(metadata)
            root.attrs["created_at"] = datetime.now().isoformat()
            
            # Create arrays for different product types
            root.create_group("frames")
            root.create_group("los_products")
            root.create_group("wind_profiles")
            root.create_group("wind_fields")
            
            self._current_run_group = root
            self._run_id = run_id
            
            logger.info(f"Created storage for run: {run_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create run storage: {e}")
            return False
    
    def store_frame(self, frame: Frame):
        """
        Store a Frame.
        
        Args:
            frame: Frame to store
        """
        if not self._current_run_group:
            logger.warning("No active run storage")
            return
        
        try:
            frames_group = self._current_run_group["frames"]
            
            # Store frame as a group
            frame_group = frames_group.create_group(frame.frame_id)
            frame_group.attrs["frame_id"] = frame.frame_id
            frame_group.attrs["timestamp"] = frame.timestamp.isoformat()
            frame_group.attrs["azimuth"] = frame.azimuth
            frame_group.attrs["elevation"] = frame.elevation
            frame_group.attrs["prf"] = frame.prf
            frame_group.attrs["metadata"] = json.dumps(frame.metadata)
            
            # Store range gates
            frame_group.create_dataset("range_gates", data=frame.range_gates)
            
            # Store shots (store I/Q samples for first shot as example)
            if frame.shots:
                shots_group = frame_group.create_group("shots")
                for i, shot in enumerate(frame.shots[:10]):  # Limit for storage
                    shot_group = shots_group.create_group(shot.shot_id)
                    shot_group.create_dataset("iq_samples", data=shot.iq_samples)
                    shot_group.attrs["timestamp"] = shot.timestamp.isoformat()
                    shot_group.attrs["trigger_index"] = shot.trigger_index
            
        except Exception as e:
            logger.error(f"Failed to store frame: {e}")
    
    def store_los_products(self, products: list[LOSVelocityProduct], frame_id: str):
        """Store LOS velocity products"""
        if not self._current_run_group:
            return
        
        try:
            los_group = self._current_run_group["los_products"]
            frame_los = los_group.create_group(frame_id)
            
            for product in products:
                gate_group = frame_los.create_group(product.gate_id)
                gate_group.attrs["range"] = product.range
                gate_group.attrs["los_velocity"] = product.los_velocity
                gate_group.attrs["snr"] = product.snr
                gate_group.attrs["backscatter"] = product.backscatter
                gate_group.attrs["uncertainty"] = product.uncertainty
                gate_group.attrs["qc_reason"] = product.qc_reason
                gate_group.create_dataset("qc_mask", data=product.qc_mask)
                
                if product.spectrum is not None:
                    gate_group.create_dataset("spectrum", data=product.spectrum)
                if product.frequencies is not None:
                    gate_group.create_dataset("frequencies", data=product.frequencies)
        
        except Exception as e:
            logger.error(f"Failed to store LOS products: {e}")
    
    def store_wind_profiles(self, profiles: list[WindProfileProduct], frame_id: str):
        """Store wind profile products"""
        if not self._current_run_group:
            return
        
        try:
            profiles_group = self._current_run_group["wind_profiles"]
            frame_profiles = profiles_group.create_group(frame_id)
            
            for profile in profiles:
                alt_group = frame_profiles.create_group(f"alt_{profile.altitude:.1f}")
                alt_group.attrs["altitude"] = profile.altitude
                alt_group.attrs["u"] = profile.u
                alt_group.attrs["v"] = profile.v
                alt_group.attrs["w"] = profile.w
                alt_group.attrs["speed"] = profile.speed
                alt_group.attrs["direction"] = profile.direction
                alt_group.attrs["num_beams"] = profile.num_beams
                alt_group.create_dataset("qc_mask", data=profile.qc_mask)
        
        except Exception as e:
            logger.error(f"Failed to store wind profiles: {e}")
    
    def close_run_storage(self):
        """Close current run storage"""
        self._current_run_group = None
        self._run_id = None

