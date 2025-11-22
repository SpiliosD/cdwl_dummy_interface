"""
Main entry point for CDWL software suite
"""

import logging
import sys
from pathlib import Path

# Add proto directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import logging

from .drivers import LaserDriver, PeriscopeDriver, DAQDriver, TimingDriver, SafetyDriver
from .control import InstrumentStateManager, ScanScheduler, RunManager, HealthMonitor, EventBus
from .acquisition import AcquisitionEngine
from .processing import ProcessingEngine
from .api import CDWLAPIServer

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Main function"""
    logger.info("Starting CDWL Software Suite")
    
    # Initialize drivers
    laser = LaserDriver()
    periscope = PeriscopeDriver()
    daq = DAQDriver()
    timing = TimingDriver()
    safety = SafetyDriver()
    
    # Initialize control layer
    state_manager = InstrumentStateManager()
    scan_scheduler = ScanScheduler(periscope)
    run_manager = RunManager()
    event_bus = EventBus()
    health_monitor = HealthMonitor(lambda: state_manager._force_safe_state())
    
    # Initialize processing layers
    acquisition = AcquisitionEngine(daq, timing, periscope)
    processing = ProcessingEngine()
    
    # Initialize API server
    api_server = CDWLAPIServer()
    
    try:
        # Start API server
        api_server.start()
        
        logger.info("CDWL Software Suite started successfully")
        logger.info("Press Ctrl+C to stop")
        
        # Main loop would go here
        import time
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        api_server.stop()
        logger.info("CDWL Software Suite stopped")


if __name__ == "__main__":
    main()

