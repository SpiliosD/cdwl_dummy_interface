"""
Replay Engine

Provides deterministic replay of stored data.
Replay must match live output exactly.
"""

import zarr
from typing import Iterator, Optional
import logging

from ..acquisition import Frame

logger = logging.getLogger(__name__)


class ReplayEngine:
    """
    Replay engine for deterministic data replay.
    
    Streams Frames exactly as they were in live mode.
    """
    
    def __init__(self, storage_path: str, run_id: str):
        self.storage_path = storage_path
        self.run_id = run_id
        self._run_group: Optional[zarr.Group] = None
    
    def open(self) -> bool:
        """Open replay storage"""
        try:
            run_path = f"{self.storage_path}/{self.run_id}"
            store = zarr.DirectoryStore(run_path)
            self._run_group = zarr.group(store=store)
            return True
        except Exception as e:
            logger.error(f"Failed to open replay storage: {e}")
            return False
    
    def get_frames(self) -> Iterator[Frame]:
        """
        Get frames in deterministic order.
        
        Yields:
            Frame objects in chronological order
        """
        if not self._run_group:
            return
        
        frames_group = self._run_group.get("frames", None)
        if not frames_group:
            return
        
        # Get frame IDs and sort by timestamp
        frame_ids = list(frames_group.keys())
        frame_timestamps = []
        for frame_id in frame_ids:
            frame_group = frames_group[frame_id]
            timestamp_str = frame_group.attrs.get("timestamp", "")
            frame_timestamps.append((frame_id, timestamp_str))
        
        # Sort by timestamp
        frame_timestamps.sort(key=lambda x: x[1])
        
        # Yield frames (simplified - would reconstruct full Frame objects)
        for frame_id, _ in frame_timestamps:
            # In a full implementation, would reconstruct Frame from stored data
            yield None  # Placeholder

