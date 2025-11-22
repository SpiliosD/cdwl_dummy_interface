"""
Test Licel Waverider Connection

This test method verifies:
1. Licel repository is found and importable
2. Connection to Waverider hardware can be established
3. Basic communication with the device works

CONFIGURATION:
Edit the values below to configure the test without command-line arguments.
"""

import sys
import logging
import signal
import time
import os
import struct
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

# ============================================================================
# CONFIGURATION - Edit these values as needed
# ============================================================================

# Waverider connection settings
WAVERIDER_IP = "192.168.1.100"  # IP address of your Waverider device
WAVERIDER_PORT = 2055            # TCP port (default: 2055)

# Waverider configuration
FFT_SIZE = 1024                  # FFT size: 32, 64, 128, 256, 512, or 1024
SHOTS = 1000                     # Number of shots per acquisition
MAX_RANGE_METERS = 15000         # Maximum range in meters
SAMPLING_RATE_HZ = 250000000     # Sampling rate (250 MHz for Waverider)

# Test options - Enable/disable which tests to run
RUN_IMPORT_TEST = True           # Test if Licel modules can be imported
RUN_CONNECTION_TEST = True       # Test TCP/IP connection (requires IP)
RUN_CONFIGURATION_TEST = True    # Test Waverider configuration (requires IP)
RUN_MEASUREMENT_TEST = False     # Run continuous measurement test

# Measurement test configuration (only used if RUN_MEASUREMENT_TEST = True)
MEASUREMENT_DURATION_SEC = 0     # How long to run measurement (0 = until stopped, Ctrl+C)
# Absolute path to folder for saving measurement data
# Examples:
#   Windows: r"C:\Users\YourName\measurement_data"
#   Linux/Mac: "/home/username/measurement_data"
#   Relative: "sandbox/measurement_data" (will be relative to script location)
MEASUREMENT_DATA_FOLDER = "sandbox/measurement_data"  # Folder to save measurement data
MEASUREMENT_SAVE_FORMAT = "binary"  # Format: "binary" (raw binary data as received)
MEASUREMENT_SAVE_INTERVAL = 1    # Save data every N acquisitions (1 = save all)

# Logging
VERBOSE_LOGGING = False          # Enable verbose/debug logging
LOG_LEVEL = logging.INFO         # Logging level: DEBUG, INFO, WARNING, ERROR

# ============================================================================
# End of configuration
# ============================================================================

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Try to import Licel modules
try:
    from Licel import licel_tcpip, licel_wind
    LICEL_AVAILABLE = True
except ImportError as e:
    LICEL_AVAILABLE = False
    print(f"ERROR: Licel modules not available: {e}")
    print("Make sure the Licel repository is cloned in external/Licel_TCPIP_Python")

# Configure logging (will be updated based on configuration)
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Update log level if verbose is enabled
if VERBOSE_LOGGING:
    logging.getLogger().setLevel(logging.DEBUG)

# Global flag for graceful shutdown
_measurement_running = False
_measurement_should_stop = False


def test_licel_import() -> bool:
    """
    Test if Licel modules can be imported.
    
    Returns:
        True if import successful, False otherwise
    """
    logger.info("Testing Licel module import...")
    
    if not LICEL_AVAILABLE:
        logger.error("Licel modules not available")
        return False
    
    try:
        # Test imports
        from Licel import licel_tcpip
        from Licel import licel_wind
        from Licel import licel_netCDF
        
        logger.info("✓ Licel modules imported successfully")
        logger.info(f"  - licel_tcpip: {licel_tcpip}")
        logger.info(f"  - licel_wind: {licel_wind}")
        logger.info(f"  - licel_netCDF: {licel_netCDF}")
        
        return True
        
    except ImportError as e:
        logger.error(f"Failed to import Licel modules: {e}")
        return False


def test_licel_connection(
    ip_address: str,
    port: int = 2055,
    timeout: float = 5.0
) -> Dict[str, Any]:
    """
    Test connection to Licel Waverider hardware.
    
    Args:
        ip_address: IP address of the Waverider device
        port: TCP port (default: 2055)
        timeout: Connection timeout in seconds
        
    Returns:
        Dictionary with test results:
        {
            "success": bool,
            "connected": bool,
            "device_info": dict,
            "error": str (if failed)
        }
    """
    logger.info(f"Testing connection to Licel Waverider at {ip_address}:{port}...")
    
    if not LICEL_AVAILABLE:
        return {
            "success": False,
            "connected": False,
            "device_info": {},
            "error": "Licel modules not available"
        }
    
    try:
        from Licel import licel_tcpip
        
        # Create EthernetController (based on licel_tcpip.py structure)
        logger.info("Creating EthernetController...")
        ethernet_controller = licel_tcpip.EthernetController(ip=ip_address, port=port)
        
        # Test connection
        logger.info("Opening connection...")
        try:
            ethernet_controller.openConnection()
            logger.info("✓ Command socket connection established")
            
            # Try to get device information
            device_info = {}
            if hasattr(ethernet_controller, 'hardwareInfos'):
                device_info = ethernet_controller.hardwareInfos
            
            # Try to get IDN (identification)
            try:
                if hasattr(ethernet_controller.Tr, 'reqIDN'):
                    idn = ethernet_controller.Tr.reqIDN()
                    device_info['IDN'] = idn
                    logger.info(f"✓ Device IDN: {idn}")
            except Exception as e:
                logger.debug(f"Could not get IDN: {e}")
            
            # Close connection
            ethernet_controller.shutdownConnection()
            logger.info("✓ Connection closed cleanly")
            
            return {
                "success": True,
                "connected": True,
                "device_info": device_info,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            # Try to close if partially opened
            try:
                ethernet_controller.shutdownConnection()
            except:
                pass
            
            return {
                "success": False,
                "connected": False,
                "device_info": {},
                "error": str(e)
            }
            
    except Exception as e:
        logger.error(f"Connection test failed: {e}")
        return {
            "success": False,
            "connected": False,
            "device_info": {},
            "error": str(e)
        }


def test_waverider_configuration(
    ip_address: str,
    port: int = 2055,
    fft_size: int = 1024,
    shots: int = 1000
) -> Dict[str, Any]:
    """
    Test Waverider configuration and initialization.
    
    Args:
        ip_address: IP address of the Waverider
        port: TCP port
        fft_size: FFT size (32, 64, 128, 256, 512, 1024)
        shots: Number of shots per acquisition
        
    Returns:
        Dictionary with configuration test results
    """
    logger.info(f"Testing Waverider configuration (FFT size: {fft_size}, Shots: {shots})...")
    
    if not LICEL_AVAILABLE:
        return {
            "success": False,
            "configured": False,
            "error": "Licel modules not available"
        }
    
    try:
        from Licel import licel_tcpip, licel_wind
        
        # Create EthernetController first
        logger.info("Creating EthernetController...")
        ethernet_controller = licel_tcpip.EthernetController(ip=ip_address, port=port)
        
        # Open connection
        logger.info("Opening connection...")
        ethernet_controller.openConnection()
        
        # Create Waverider instance (requires EthernetController)
        logger.info("Creating Waverider instance...")
        waverider = licel_wind.Waverider(ethernet_controller)
        
        # Configure Waverider
        logger.info("Configuring Waverider...")
        # Based on waverider_example.py and licel_wind.py structure
        if hasattr(waverider, 'setShots'):
            waverider.setShots(shots)
            logger.info(f"✓ Shots set to {shots}")
        
        if hasattr(waverider, 'setFFTsize'):
            waverider.setFFTsize(fft_size)
            logger.info(f"✓ FFT size set to {fft_size}")
        elif fft_size in waverider.possibleFFTSIZE:
            # Use the setter command
            waverider.setFFTsize(fft_size)
            logger.info(f"✓ FFT size set to {fft_size}")
        else:
            logger.warning(f"FFT size {fft_size} not in allowed values: {waverider.possibleFFTSIZE}")
        
        # Verify configuration
        config_info = {}
        if hasattr(waverider, 'reqShots'):
            config_info['shots'] = waverider.reqShots()
        if hasattr(waverider, 'reqFFTsize'):
            config_info['fft_size'] = waverider.reqFFTsize()
        
        logger.info(f"✓ Waverider configured: {config_info}")
        
        # Close connection
        ethernet_controller.shutdownConnection()
        
        return {
            "success": True,
            "configured": True,
            "fft_size": fft_size,
            "shots": shots,
            "config_info": config_info,
            "error": None
        }
        
    except Exception as e:
        logger.error(f"Waverider configuration failed: {e}")
        # Try to close connection if opened
        try:
            if 'ethernet_controller' in locals():
                ethernet_controller.shutdownConnection()
        except:
            pass
        
        return {
            "success": False,
            "configured": False,
            "error": str(e)
        }


def signal_handler(signum, frame):
    """Handle interrupt signals for graceful shutdown"""
    global _measurement_should_stop
    logger.info("\nSignal received, stopping measurement...")
    _measurement_should_stop = True


def test_measurement(
    ip_address: str,
    port: int = 2055,
    fft_size: int = 1024,
    shots: int = 1000,
    max_range_meters: int = 15000,
    sampling_rate_hz: float = 250000000,
    duration_sec: float = 0,
    data_folder: str = "measurement_data",
    save_format: str = "numpy",
    save_interval: int = 1
) -> Dict[str, Any]:
    """
    Test continuous measurement acquisition.
    
    Starts a measurement, continuously pulls data, and saves it to files.
    Measurement runs until duration expires or script is stopped (Ctrl+C).
    
    Args:
        ip_address: IP address of Waverider
        port: TCP port
        fft_size: FFT size
        shots: Number of shots per acquisition
        max_range_meters: Maximum range in meters
        sampling_rate_hz: Sampling rate in Hz
        duration_sec: Measurement duration in seconds (0 = run until stopped)
        data_folder: Folder to save measurement data
        save_format: Format to save data ("binary" - raw binary format as received)
        save_interval: Save data every N acquisitions
        
    Returns:
        Dictionary with measurement test results
    """
    global _measurement_running, _measurement_should_stop
    
    logger.info("=" * 60)
    logger.info("Measurement Test")
    logger.info("=" * 60)
    logger.info(f"IP Address: {ip_address}:{port}")
    logger.info(f"FFT Size: {fft_size}")
    logger.info(f"Shots: {shots}")
    logger.info(f"Max Range: {max_range_meters}m")
    logger.info(f"Duration: {duration_sec}s ({'until stopped' if duration_sec == 0 else 'fixed'})")
    logger.info(f"Data Folder: {data_folder}")
    logger.info(f"Save Format: {save_format}")
    logger.info("=" * 60)
    
    if not LICEL_AVAILABLE:
        return {
            "success": False,
            "error": "Licel modules not available",
            "files_saved": []
        }
    
    # Create data folder (handles both absolute and relative paths)
    data_path = Path(data_folder)
    
    # If path is not absolute, make it relative to script location
    if not data_path.is_absolute():
        script_dir = Path(__file__).parent.parent
        data_path = script_dir / data_path
    
    # Create directory if it doesn't exist
    data_path.mkdir(parents=True, exist_ok=True)
    logger.info(f"Data folder: {data_path.absolute()}")
    logger.info(f"  (Absolute path: {data_path.absolute()})")
    
    try:
        from Licel import licel_tcpip, licel_wind, licel_netCDF
        
        # Create EthernetController and Waverider
        logger.info("Initializing connection...")
        ethernet_controller = licel_tcpip.EthernetController(ip=ip_address, port=port)
        ethernet_controller.openConnection()
        
        waverider = licel_wind.Waverider(ethernet_controller)
        
        # Configure Waverider
        logger.info("Configuring Waverider...")
        waverider.setShots(shots)
        waverider.setFFTsize(fft_size)
        
        # Calculate number of FFT bins for the range
        num_fft = waverider.getRangebins(max_range_meters, fft_size, sampling_rate_hz)
        waverider.setNumFFT(num_fft)
        
        logger.info(f"Configuration complete:")
        logger.info(f"  - Shots: {waverider.getShotsSettings()}")
        logger.info(f"  - FFT Size: {waverider.getFFTsize()}")
        logger.info(f"  - Num FFT: {waverider.getNumFFT()}")
        logger.info(f"  - Range bins: {num_fft}")
        
        # For binary format, we don't need NetCDF wrapper
        # Data will be saved as raw binary files
        
        # Start measurement
        logger.info("\n" + "=" * 60)
        logger.info("Starting measurement...")
        logger.info("Press Ctrl+C to stop gracefully")
        logger.info("=" * 60)
        
        _measurement_running = True
        _measurement_should_stop = False
        
        acquisition_count = 0
        files_saved = []
        start_time = time.time()
        
        try:
            while True:
                # Check if we should stop
                if _measurement_should_stop:
                    logger.info("Stop signal received, finishing current acquisition...")
                    break
                
                # Check duration
                if duration_sec > 0:
                    elapsed = time.time() - start_time
                    if elapsed >= duration_sec:
                        logger.info(f"Duration limit reached ({duration_sec}s), stopping...")
                        break
                
                # Start acquisition
                logger.info(f"Starting acquisition #{acquisition_count + 1}...")
                waverider.startAcq()
                
                # Wait for data to be available
                data_available = False
                wait_start = time.time()
                while not data_available:
                    if _measurement_should_stop:
                        break
                    data_available = waverider.isDataAvailable()
                    if not data_available:
                        time.sleep(0.001)  # 1ms sleep
                        # Timeout after 30 seconds
                        if time.time() - wait_start > 30:
                            logger.warning("Timeout waiting for data")
                            break
                
                if not data_available:
                    logger.warning("Data not available, skipping this acquisition")
                    continue
                
                # Get raw binary data directly from Waverider
                logger.info("Data available, retrieving raw binary data...")
                
                try:
                    # Get raw binary data as it comes from the device
                    # getRawData() returns bytearray with raw data package:
                    # 4 bytes payload size padding + 8 bytes timestamp + 8 bytes zero padding + payload (8*2^15 bytes)
                    raw_data = waverider.getRawData()
                    
                    if raw_data is None or len(raw_data) == 0:
                        logger.warning("No raw data received, skipping this acquisition")
                        continue
                    
                    current_shots = waverider.getCurrentShots()
                    device_timestamp = waverider.getMSEC()  # Get device timestamp
                    
                    logger.info(f"  - Raw data size: {len(raw_data)} bytes")
                    logger.info(f"  - Device timestamp: {device_timestamp} ms")
                    logger.info(f"  - Current shots: {current_shots}")
                    
                    # Save raw binary data if interval matches
                    if acquisition_count % save_interval == 0:
                        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                        
                        # Save as raw binary file - data exactly as received from device
                        binary_file = data_path / f"acquisition_{acquisition_count:04d}_{timestamp_str}.bin"
                        
                        try:
                            # Write raw binary data to file exactly as received
                            # No processing, no conversion - pure binary dump
                            with open(binary_file, 'wb') as f:
                                # Write minimal header for identification (optional metadata)
                                # Format: [acquisition_number (uint32), device_timestamp (uint64), shots (uint32), raw_data_size (uint32)]
                                header = struct.pack('<I', acquisition_count)  # Acquisition number (4 bytes)
                                header += struct.pack('<Q', device_timestamp)  # Device timestamp in ms (8 bytes)
                                header += struct.pack('<I', current_shots)  # Shots (4 bytes)
                                header += struct.pack('<I', len(raw_data))  # Raw data size (4 bytes)
                                
                                f.write(header)
                                # Write raw binary data exactly as received from device
                                f.write(raw_data)
                                f.flush()  # Ensure data is written immediately
                                os.fsync(f.fileno())  # Force write to disk (no buffering)
                            
                            files_saved.append(str(binary_file))
                            logger.info(f"  - Saved binary: {binary_file.name} ({len(raw_data)} bytes raw data)")
                        except Exception as e:
                            logger.error(f"  - Binary save error: {e}")
                            import traceback
                            logger.debug(traceback.format_exc())
                
                except Exception as e:
                    logger.error(f"Error retrieving raw data: {e}")
                    import traceback
                    logger.debug(traceback.format_exc())
                    continue
                
                acquisition_count += 1
                logger.info(f"Acquisition #{acquisition_count} completed\n")
        
        except KeyboardInterrupt:
            logger.info("\nKeyboard interrupt received, stopping measurement...")
        except Exception as e:
            logger.error(f"Error during measurement: {e}")
            raise
        
        finally:
            # Cleanup - but DO NOT delete any data files
            _measurement_running = False
            logger.info("\n" + "=" * 60)
            logger.info("Stopping measurement...")
            logger.info("NOTE: All binary data files are preserved in the data folder")
            
            # Close connection
            try:
                ethernet_controller.shutdownConnection()
                logger.info("Connection closed")
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")
            
            elapsed_time = time.time() - start_time
            logger.info(f"\nMeasurement Summary:")
            logger.info(f"  - Total acquisitions: {acquisition_count}")
            logger.info(f"  - Elapsed time: {elapsed_time:.2f}s")
            logger.info(f"  - Files saved: {len(files_saved)}")
            logger.info(f"  - Data folder: {data_path.absolute()}")
            logger.info(f"  - All binary data files preserved (no cleanup performed)")
            logger.info("=" * 60)
        
        return {
            "success": True,
            "acquisitions": acquisition_count,
            "files_saved": files_saved,
            "data_folder": str(data_path.absolute()),
            "elapsed_time": elapsed_time,
            "error": None
        }
        
    except Exception as e:
        logger.error(f"Measurement test failed: {e}")
        import traceback
        logger.debug(traceback.format_exc())
        return {
            "success": False,
            "acquisitions": 0,
            "files_saved": [],
            "error": str(e)
        }


def run_all_tests(
    ip_address: Optional[str] = None,
    port: int = 2055,
    fft_size: int = 1024,
    shots: int = 1000,
    run_import: bool = True,
    run_connection: bool = True,
    run_configuration: bool = True,
    run_measurement: bool = False,
    measurement_duration: float = 0,
    measurement_data_folder: str = "measurement_data",
    measurement_save_format: str = "numpy"
) -> Dict[str, Any]:
    """
    Run all Licel connection tests.
    
    Args:
        ip_address: IP address (if None, only import test runs)
        port: TCP port
        run_import: Whether to run import test
        run_connection: Whether to run connection test
        run_configuration: Whether to run configuration test
        
    Returns:
        Dictionary with all test results
    """
    logger.info("=" * 60)
    logger.info("Licel Connection Test Suite")
    logger.info("=" * 60)
    logger.info(f"Configuration:")
    logger.info(f"  IP Address: {ip_address or 'Not provided'}")
    logger.info(f"  Port: {port}")
    logger.info(f"  FFT Size: {fft_size}")
    logger.info(f"  Shots: {shots}")
    logger.info("=" * 60)
    
    results = {
        "import_test": {},
        "connection_test": {},
        "configuration_test": {},
        "overall_success": False
    }
    
    # Test 1: Import
    if run_import:
        logger.info("\n[Test 1] Testing Licel module import...")
        import_success = test_licel_import()
        results["import_test"] = {
            "success": import_success,
            "message": "Licel modules imported" if import_success else "Licel modules not available"
        }
        
        if not import_success:
            logger.error("\n❌ Import test failed. Cannot proceed with connection tests.")
            results["overall_success"] = False
            return results
    else:
        logger.info("\n[Test 1] Skipping import test (disabled in configuration)")
        results["import_test"] = {"skipped": True, "reason": "Disabled in configuration"}
    
    # Test 2: Connection (if IP provided and enabled)
    if ip_address and run_connection:
        logger.info(f"\n[Test 2] Testing connection to {ip_address}:{port}...")
        connection_result = test_licel_connection(ip_address, port)
        results["connection_test"] = connection_result
        
        if connection_result["success"]:
            logger.info("✓ Connection test passed")
        else:
            logger.error(f"✗ Connection test failed: {connection_result.get('error', 'Unknown error')}")
        
        # Test 3: Configuration (if connection successful and enabled)
        if connection_result["success"] and run_configuration:
            logger.info("\n[Test 3] Testing Waverider configuration...")
            config_result = test_waverider_configuration(ip_address, port, fft_size, shots)
            results["configuration_test"] = config_result
            
            if config_result["success"]:
                logger.info("✓ Configuration test passed")
            else:
                logger.error(f"✗ Configuration test failed: {config_result.get('error', 'Unknown error')}")
        elif not run_configuration:
            logger.info("\n[Test 3] Skipping configuration test (disabled in configuration)")
            results["configuration_test"] = {"skipped": True, "reason": "Disabled in configuration"}
    else:
        if not ip_address:
            logger.info("\n[Test 2] Skipping connection test (no IP address provided)")
            logger.info("[Test 3] Skipping configuration test (no IP address provided)")
            results["connection_test"] = {"skipped": True, "reason": "No IP address provided"}
            results["configuration_test"] = {"skipped": True, "reason": "No IP address provided"}
        else:
            logger.info("\n[Test 2] Skipping connection test (disabled in configuration)")
            logger.info("[Test 3] Skipping configuration test (disabled in configuration)")
            results["connection_test"] = {"skipped": True, "reason": "Disabled in configuration"}
            results["configuration_test"] = {"skipped": True, "reason": "Disabled in configuration"}
    
    # Test 4: Measurement (if IP provided and enabled)
    results["measurement_test"] = {}
    if ip_address and run_measurement:
        logger.info("\n[Test 4] Starting measurement test...")
        logger.info("This will run until duration expires or you press Ctrl+C")
        
        # Setup signal handler for graceful shutdown
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        measurement_result = test_measurement(
            ip_address=ip_address,
            port=port,
            fft_size=fft_size,
            shots=shots,
            max_range_meters=MAX_RANGE_METERS,
            sampling_rate_hz=SAMPLING_RATE_HZ,
            duration_sec=measurement_duration,
            data_folder=measurement_data_folder,
            save_format=measurement_save_format,
            save_interval=MEASUREMENT_SAVE_INTERVAL
        )
        results["measurement_test"] = measurement_result
        
        if measurement_result["success"]:
            logger.info("✓ Measurement test completed")
        else:
            logger.error(f"✗ Measurement test failed: {measurement_result.get('error', 'Unknown error')}")
    else:
        if not ip_address:
            logger.info("\n[Test 4] Skipping measurement test (no IP address provided)")
            results["measurement_test"] = {"skipped": True, "reason": "No IP address provided"}
        elif not run_measurement:
            logger.info("\n[Test 4] Skipping measurement test (disabled in configuration)")
            results["measurement_test"] = {"skipped": True, "reason": "Disabled in configuration"}
    
    # Overall result
    import_passed = results["import_test"].get("success", False) if run_import else True
    connection_passed = (
        results["connection_test"].get("success", False) if (ip_address and run_connection) else True
    )
    
    results["overall_success"] = import_passed and connection_passed
    
    logger.info("\n" + "=" * 60)
    if results["overall_success"]:
        logger.info("✓ All enabled tests passed!")
    else:
        logger.info("✗ Some tests failed")
    logger.info("=" * 60)
    
    return results


if __name__ == "__main__":
    # ============================================================================
    # Run tests using configuration from top of file
    # No command-line arguments needed - just edit the configuration section above
    # ============================================================================
    
    # Update logging if verbose
    if VERBOSE_LOGGING:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Verbose logging enabled")
    
    # Run tests using configuration from top of file
    results = run_all_tests(
        ip_address=WAVERIDER_IP if WAVERIDER_IP else None,
        port=WAVERIDER_PORT,
        fft_size=FFT_SIZE,
        shots=SHOTS,
        run_import=RUN_IMPORT_TEST,
        run_connection=RUN_CONNECTION_TEST,
        run_configuration=RUN_CONFIGURATION_TEST,
        run_measurement=RUN_MEASUREMENT_TEST,
        measurement_duration=MEASUREMENT_DURATION_SEC,
        measurement_data_folder=MEASUREMENT_DATA_FOLDER,
        measurement_save_format=MEASUREMENT_SAVE_FORMAT
    )
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary:")
    print("=" * 60)
    
    if RUN_IMPORT_TEST:
        status = '✓ PASS' if results['import_test'].get('success') else '✗ FAIL'
        if results['import_test'].get('skipped'):
            status = '⊘ SKIP'
        print(f"Import Test:        {status}")
    
    if WAVERIDER_IP and RUN_CONNECTION_TEST:
        status = '✓ PASS' if results['connection_test'].get('success') else '✗ FAIL'
        if results['connection_test'].get('skipped'):
            status = '⊘ SKIP'
        print(f"Connection Test:    {status}")
    
    if WAVERIDER_IP and RUN_CONFIGURATION_TEST:
        status = '✓ PASS' if results['configuration_test'].get('success') else '✗ FAIL'
        if results['configuration_test'].get('skipped'):
            status = '⊘ SKIP'
        print(f"Configuration Test: {status}")
    
    if WAVERIDER_IP and RUN_MEASUREMENT_TEST:
        status = '✓ PASS' if results['measurement_test'].get('success') else '✗ FAIL'
        if results['measurement_test'].get('skipped'):
            status = '⊘ SKIP'
        print(f"Measurement Test:   {status}")
        if results['measurement_test'].get('success'):
            print(f"  - Acquisitions: {results['measurement_test'].get('acquisitions', 0)}")
            print(f"  - Files saved: {len(results['measurement_test'].get('files_saved', []))}")
            print(f"  - Data folder: {results['measurement_test'].get('data_folder', 'N/A')}")
    
    overall_status = '✓ PASS' if results['overall_success'] else '✗ FAIL'
    print(f"Overall:            {overall_status}")
    print("=" * 60)
    
    # Exit with appropriate code
    sys.exit(0 if results["overall_success"] else 1)

