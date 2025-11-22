"""
Instrument State Manager (FSM)

Implements finite state machine with HARD SAFE state.
"""

from enum import Enum
from typing import Optional, Callable, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class InstrumentState(Enum):
    """Instrument states"""
    OFF = "OFF"
    WARMUP = "WARMUP"
    READY = "READY"
    RUNNING = "RUNNING"
    FAULT = "FAULT"
    SAFE = "SAFE"  # Hard override state


class InstrumentStateManager:
    """
    Instrument State Manager with FSM.
    
    SAFE state has highest priority and overrides all other states.
    """
    
    def __init__(self):
        self._state = InstrumentState.OFF
        self._previous_state = InstrumentState.OFF
        self._state_change_callbacks: List[Callable[[InstrumentState, InstrumentState], None]] = []
        self._safe_state_forced = False
        
    @property
    def state(self) -> InstrumentState:
        """Get current state"""
        return self._state
    
    def transition_to(self, target_state: InstrumentState, force: bool = False) -> bool:
        """
        Transition to target state.
        
        Args:
            target_state: Target state
            force: Force transition (bypasses validation)
            
        Returns:
            True if transition successful, False otherwise
        """
        # SAFE state can always be entered
        if target_state == InstrumentState.SAFE:
            return self._force_safe_state()
        
        # Cannot leave SAFE state without explicit reset
        if self._state == InstrumentState.SAFE and not force:
            logger.warning("Cannot leave SAFE state without explicit reset")
            return False
        
        # Validate transition
        if not self._is_valid_transition(self._state, target_state):
            logger.warning(f"Invalid transition: {self._state.value} -> {target_state.value}")
            return False
        
        # Perform transition
        old_state = self._state
        self._previous_state = old_state
        self._state = target_state
        
        logger.info(f"State transition: {old_state.value} -> {target_state.value}")
        
        # Notify callbacks
        for callback in self._state_change_callbacks:
            try:
                callback(old_state, target_state)
            except Exception as e:
                logger.error(f"State change callback error: {e}")
        
        return True
    
    def _is_valid_transition(self, from_state: InstrumentState, to_state: InstrumentState) -> bool:
        """Check if transition is valid"""
        # State transition table
        valid_transitions = {
            InstrumentState.OFF: [InstrumentState.WARMUP, InstrumentState.SAFE],
            InstrumentState.WARMUP: [InstrumentState.READY, InstrumentState.FAULT, InstrumentState.SAFE],
            InstrumentState.READY: [InstrumentState.RUNNING, InstrumentState.FAULT, InstrumentState.SAFE, InstrumentState.OFF],
            InstrumentState.RUNNING: [InstrumentState.READY, InstrumentState.FAULT, InstrumentState.SAFE],
            InstrumentState.FAULT: [InstrumentState.READY, InstrumentState.SAFE, InstrumentState.OFF],
            InstrumentState.SAFE: [],  # Can only leave via explicit reset
        }
        
        return to_state in valid_transitions.get(from_state, [])
    
    def _force_safe_state(self) -> bool:
        """Force transition to SAFE state"""
        if self._state != InstrumentState.SAFE:
            old_state = self._state
            self._previous_state = old_state
            self._state = InstrumentState.SAFE
            self._safe_state_forced = True
            
            logger.critical(f"FORCED SAFE STATE from {old_state.value}")
            
            # Notify callbacks
            for callback in self._state_change_callbacks:
                try:
                    callback(old_state, InstrumentState.SAFE)
                except Exception as e:
                    logger.error(f"State change callback error: {e}")
        
        return True
    
    def reset_safe_state(self) -> bool:
        """
        Reset from SAFE state.
        
        Returns:
            True if reset successful
        """
        if self._state != InstrumentState.SAFE:
            return False
        
        # Reset to previous state or READY
        target_state = self._previous_state if self._previous_state != InstrumentState.SAFE else InstrumentState.READY
        
        old_state = self._state
        self._state = target_state
        self._previous_state = old_state
        self._safe_state_forced = False
        
        logger.info(f"SAFE state reset: {old_state.value} -> {target_state.value}")
        
        # Notify callbacks
        for callback in self._state_change_callbacks:
            try:
                callback(old_state, target_state)
            except Exception as e:
                logger.error(f"State change callback error: {e}")
        
        return True
    
    def register_state_change_callback(self, callback: Callable[[InstrumentState, InstrumentState], None]):
        """Register callback for state changes"""
        self._state_change_callbacks.append(callback)
    
    def is_safe(self) -> bool:
        """Check if in SAFE state"""
        return self._state == InstrumentState.SAFE
    
    def can_run(self) -> bool:
        """Check if system can run (READY or RUNNING)"""
        return self._state in [InstrumentState.READY, InstrumentState.RUNNING]

