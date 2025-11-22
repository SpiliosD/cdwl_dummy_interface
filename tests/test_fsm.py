"""
Tests for FSM
"""

import pytest
from cdwl_suite.control import InstrumentStateManager, InstrumentState


def test_fsm_initial_state():
    """Test FSM starts in OFF state"""
    fsm = InstrumentStateManager()
    assert fsm.state == InstrumentState.OFF


def test_fsm_transition_off_to_warmup():
    """Test valid transition OFF -> WARMUP"""
    fsm = InstrumentStateManager()
    assert fsm.transition_to(InstrumentState.WARMUP)
    assert fsm.state == InstrumentState.WARMUP


def test_fsm_transition_invalid():
    """Test invalid transition"""
    fsm = InstrumentStateManager()
    # Cannot go directly from OFF to RUNNING
    assert not fsm.transition_to(InstrumentState.RUNNING)


def test_fsm_safe_state():
    """Test SAFE state can always be entered"""
    fsm = InstrumentStateManager()
    fsm.transition_to(InstrumentState.READY)
    assert fsm.state == InstrumentState.READY
    
    # SAFE can always be entered
    assert fsm.transition_to(InstrumentState.SAFE)
    assert fsm.state == InstrumentState.SAFE
    
    # Cannot leave SAFE without reset
    assert not fsm.transition_to(InstrumentState.READY)
    
    # Reset from SAFE
    assert fsm.reset_safe_state()
    assert fsm.state != InstrumentState.SAFE

