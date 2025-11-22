"""
Tests for driver layer
"""

import pytest
from cdwl_suite.drivers import LaserDriver, PeriscopeDriver, DAQDriver, TimingDriver, SafetyDriver


def test_laser_driver_creation():
    """Test laser driver creation"""
    driver = LaserDriver()
    assert driver.name == "laser"
    assert not driver._configured


def test_periscope_driver_creation():
    """Test periscope driver creation"""
    driver = PeriscopeDriver()
    assert driver.name == "periscope"


def test_daq_driver_creation():
    """Test DAQ driver creation"""
    driver = DAQDriver()
    assert driver.name == "daq"


def test_timing_driver_creation():
    """Test timing driver creation"""
    driver = TimingDriver()
    assert driver.name == "timing"


def test_safety_driver_creation():
    """Test safety driver creation"""
    driver = SafetyDriver()
    assert driver.name == "safety"
    assert not driver._shutter_open  # Should start closed


def test_safety_emergency_stop():
    """Test safety emergency stop"""
    driver = SafetyDriver()
    driver.start()
    
    # Emergency stop should force safe state
    driver.emergency_stop()
    assert driver._emergency_stop
    assert not driver._shutter_open
    assert driver.is_safe_state_forced()

