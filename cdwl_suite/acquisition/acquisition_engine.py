"""
Acquisition Engine

Converts raw DAQ samples into Frames with timing alignment and geometry.
"""

import numpy as np
from typing import Optional, List, Callable
from datetime import datetime, timedelta
import logging
from collections import deque

from ..drivers import DAQDriver, TimingDriver, PeriscopeDriver
from .frame import Frame, Shot

logger = logging.getLogger(__name__)


class AcquisitionEngine:
    """
    Acquisition engine that converts DAQ samples into Frames.
    
    Responsibilities:
    - Convert raw samples into Shots
    - Align timing with PRF, triggers, PPS
    - Attach scan geometry (az/el from periscope)
    - Detect dropped data/trigger gaps
    - Enforce deterministic Frame boundaries
    """
    
    def __init__(
        self,
        daq_driver: DAQDriver,
        timing_driver: TimingDriver,
        periscope_driver: PeriscopeDriver,
        frame_duration: float = 1.0,  # seconds
        range_gate_size: float = 30.0,  # meters
        max_range: float = 12000.0,  # meters
    ):
        self.daq_driver = daq_driver
        self.timing_driver = timing_driver
        self.periscope_driver = periscope_driver
        
        self.frame_duration = frame_duration
        self.range_gate_size = range_gate_size
        self.max_range = max_range
        
        # Calculate range gates
        num_gates = int(max_range / range_gate_size)
        self.range_gates = np.arange(range_gate_size / 2, max_range, range_gate_size)
        
        # Frame assembly state
        self._current_frame_shots: List[Shot] = []
        self._current_frame_start: Optional[datetime] = None
        self._frame_counter = 0
        self._shot_counter = 0
        self._last_trigger_time: Optional[datetime] = None
        self._expected_prf_period: Optional[float] = None
        
        # Callbacks
        self._frame_callbacks: List[Callable[[Frame], None]] = []
        
    def start(self):
        """Start acquisition engine"""
        prf = self.timing_driver.get_prf()
        self._expected_prf_period = 1.0 / prf if prf > 0 else None
        logger.info(f"Acquisition engine started (PRF: {prf} Hz, frame duration: {self.frame_duration}s)")
    
    def stop(self):
        """Stop acquisition engine"""
        # Flush any remaining frame
        if self._current_frame_shots:
            frame = self._finalize_frame()
            self._emit_frame(frame)
        
        self._current_frame_shots = []
        self._current_frame_start = None
        logger.info("Acquisition engine stopped")
    
    def on_trigger(self, timestamp: Optional[datetime] = None):
        """
        Handle trigger event from timing subsystem.
        
        Args:
            timestamp: Trigger timestamp (if None, use current time)
        """
        if timestamp is None:
            timestamp = self.timing_driver.get_timestamp()
        
        # Check for dropped triggers
        if self._last_trigger_time and self._expected_prf_period:
            elapsed = (timestamp - self._last_trigger_time).total_seconds()
            expected = self._expected_prf_period
            if elapsed > expected * 1.5:  # More than 50% late
                dropped = int((elapsed - expected) / expected)
                logger.warning(f"Detected {dropped} dropped trigger(s)")
        
        self._last_trigger_time = timestamp
        
        # Initialize frame if needed
        if self._current_frame_start is None:
            self._current_frame_start = timestamp
            self._current_frame_shots = []
        
        # Check if we should finalize current frame
        elapsed = (timestamp - self._current_frame_start).total_seconds()
        if elapsed >= self.frame_duration:
            frame = self._finalize_frame()
            self._emit_frame(frame)
            
            # Start new frame
            self._current_frame_start = timestamp
            self._current_frame_shots = []
        
        # Acquire shot
        shot = self._acquire_shot(timestamp)
        if shot:
            self._current_frame_shots.append(shot)
    
    def _acquire_shot(self, timestamp: datetime) -> Optional[Shot]:
        """
        Acquire a single shot from DAQ.
        
        Args:
            timestamp: Trigger timestamp
            
        Returns:
            Shot object or None if acquisition failed
        """
        try:
            # Calculate samples needed for max range
            sample_rate = self.daq_driver._sample_rate
            time_to_max_range = 2 * self.max_range / 3e8  # Round-trip time
            num_samples = int(sample_rate * time_to_max_range)
            
            # Read samples from DAQ
            samples = self.daq_driver.read_samples(num_samples)
            if samples is None or len(samples) == 0:
                logger.warning("Failed to read samples from DAQ")
                return None
            
            # Calculate PRF phase
            prf = self.timing_driver.get_prf()
            prf_period = 1.0 / prf if prf > 0 else 1.0
            prf_phase = (timestamp.microsecond / 1e6) % prf_period / prf_period
            
            # Create shot
            shot_id = f"shot_{self._shot_counter:08d}"
            self._shot_counter += 1
            
            shot = Shot(
                shot_id=shot_id,
                timestamp=timestamp,
                iq_samples=samples,
                trigger_index=self._shot_counter - 1,
                prf_phase=prf_phase,
                metadata={
                    "sample_rate": sample_rate,
                    "num_samples": len(samples),
                },
            )
            
            return shot
            
        except Exception as e:
            logger.error(f"Failed to acquire shot: {e}")
            return None
    
    def _finalize_frame(self) -> Frame:
        """
        Finalize current frame with geometry and metadata.
        
        Returns:
            Complete Frame object
        """
        if not self._current_frame_shots:
            # Create empty frame
            timestamp = self._current_frame_start or self.timing_driver.get_timestamp()
        else:
            timestamp = self._current_frame_shots[0].timestamp
        
        # Get current pointing from periscope
        pos = self.periscope_driver.get_position()
        if pos:
            azimuth, elevation = pos
        else:
            azimuth = 0.0
            elevation = 0.0
            logger.warning("Failed to get periscope position, using defaults")
        
        # Check for dropped data
        prf = self.timing_driver.get_prf()
        expected_shots = int(self.frame_duration * prf) if prf > 0 else len(self._current_frame_shots)
        dropped_shots = expected_shots - len(self._current_frame_shots)
        has_dropped = dropped_shots > 0
        
        frame_id = f"frame_{self._frame_counter:08d}"
        self._frame_counter += 1
        
        frame = Frame(
            frame_id=frame_id,
            timestamp=timestamp,
            azimuth=azimuth,
            elevation=elevation,
            shots=self._current_frame_shots.copy(),
            range_gates=self.range_gates.copy(),
            prf=prf,
            data_quality_flags={
                "dropped_shots": has_dropped,
                "dropped_count": dropped_shots,
                "expected_shots": expected_shots,
            },
            metadata={
                "frame_duration": self.frame_duration,
                "range_gate_size": self.range_gate_size,
                "max_range": self.max_range,
            },
        )
        
        return frame
    
    def _emit_frame(self, frame: Frame):
        """Emit frame to all registered callbacks"""
        for callback in self._frame_callbacks:
            try:
                callback(frame)
            except Exception as e:
                logger.error(f"Frame callback error: {e}")
    
    def register_frame_callback(self, callback: Callable[[Frame], None]):
        """
        Register callback for new frames.
        
        Args:
            callback: Function that takes a Frame as argument
        """
        self._frame_callbacks.append(callback)
    
    def unregister_frame_callback(self, callback: Callable[[Frame], None]):
        """Unregister frame callback"""
        if callback in self._frame_callbacks:
            self._frame_callbacks.remove(callback)

