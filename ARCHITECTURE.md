# CDWL Software Suite Architecture

## Overview

This document describes the architecture of the Coherent Doppler Wind Lidar (CDWL) Software Suite, a complete system for controlling lidar hardware, acquiring data, processing signals, retrieving wind information, and visualizing results.

## Layered Architecture

The system follows a strict layered architecture with clear boundaries:

### 1. Device/Driver Layer (`cdwl_suite/drivers/`)

**Responsibilities:**
- Hardware abstraction for all devices
- Serial communication (laser, periscope)
- DAQ/digitizer control
- Timing/PPS/GPSDO synchronization
- Safety/interlock management

**Key Components:**
- `BaseDriver`: Abstract base class for all drivers
- `LaserDriver`: Serial-based laser control
- `PeriscopeDriver`: Beam-steering control
- `DAQDriver`: Data acquisition
- `TimingDriver`: PRF and timing synchronization
- `SafetyDriver`: Safety interlock and emergency stop (HIGHEST PRIORITY)

**Interface:**
All drivers implement: `configure()`, `start()`, `stop()`, `self_test()`, `get_status()`, `reset_fault()`

### 2. Acquisition Layer (`cdwl_suite/acquisition/`)

**Responsibilities:**
- Convert raw DAQ samples into coherent Shots and Frames
- Align timing with PRF, triggers, PPS
- Attach scan geometry (az/el from periscope)
- Detect dropped data/trigger gaps
- Enforce deterministic Frame boundaries

**Key Components:**
- `Frame`: Container for shots with geometry and timing
- `Shot`: Single lidar shot with I/Q samples
- `AcquisitionEngine`: Orchestrates shot/frame conversion

### 3. Signal Processing Layer (`cdwl_suite/processing/`)

**Responsibilities:**
- IQ calibration
- FFT Doppler spectrum estimation
- Doppler centroid estimation
- SNR/backscatter computation
- QC mask construction
- Multi-peak detection (optional)

**Key Components:**
- `ProcessingEngine`: Orchestrates processing pipeline
- `IQCalibrationOperator`: Applies phase/amplitude corrections
- `FFTOperator`: Computes power spectrum
- `DopplerEstimatorOperator`: Estimates Doppler shift
- `SNREstimatorOperator`: Computes SNR and backscatter
- `QCMaskOperator`: Creates quality control masks
- `LOSVelocityProduct`: Output product with full provenance

**Processing Pipeline:**
```
Frame → IQ Calibration → FFT → Doppler Estimation → SNR Estimation → QC → LOSVelocityProduct
```

### 4. Wind Retrieval Layer (`cdwl_suite/retrieval/`)

**Responsibilities:**
- DBS (Doppler Beam Swinging) retrieval
- VAD (Velocity Azimuth Display) retrieval
- RHI (Range Height Indicator) retrieval
- PPI (Plan Position Indicator) retrieval
- Stare mode
- Volumetric retrieval
- Coordinate transforms (Optical → Instrument → Platform → ENU)
- Uncertainty propagation
- Turbulence metrics

**Key Components:**
- `DBSRetrieval`: 4/5-beam DBS algorithm
- `VADRetrieval`: Fourier-based VAD
- `CoordinateTransform`: Coordinate system transformations
- `WindProfileProduct`: Wind at single altitude
- `WindFieldProduct`: Wind at spatial location
- `UncertaintyProduct`: Uncertainty information
- `TurbulenceProduct`: Turbulence metrics

### 5. Control & Orchestration Layer (`cdwl_suite/control/`)

**Responsibilities:**
- Instrument state management (FSM)
- Scan plan execution
- Run management
- Health monitoring
- Event bus

**Key Components:**
- `InstrumentStateManager`: FSM with HARD SAFE state
- `ScanScheduler`: Executes scan plans deterministically
- `RunManager`: Creates and manages data acquisition runs
- `HealthMonitor`: Monitors driver health
- `EventBus`: Publishes system events

**State Machine:**
```
OFF → WARMUP → READY → RUNNING
  ↓       ↓        ↓         ↓
SAFE ← SAFE ← SAFE ← SAFE (can always enter)
```

### 6. Data Model & Storage Layer (`cdwl_suite/storage/`)

**Responsibilities:**
- Zarr/HDF5 storage for scientific data
- Provenance tracking
- Config/calibration/scan plan snapshots
- Deterministic replay support

**Key Components:**
- `StorageManager`: Manages data storage
- `ReplayEngine`: Provides deterministic replay

**Storage Structure:**
```
data/
  {run_id}/
    frames/
      {frame_id}/
        shots/
        range_gates
    los_products/
    wind_profiles/
    wind_fields/
```

### 7. External API Layer (`cdwl_suite/api/`)

**Responsibilities:**
- gRPC + Protobuf services
- Remote API access
- Live and replay data streaming

**Services:**
- `InstrumentControlService`: State control
- `CalibrationService`: Calibration management
- `DataStreamService`: Data streaming
- `RunArchiveService`: Run management
- `EventService`: Event streaming

### 8. Visualization Layer (`ui/`)

**Responsibilities:**
- Operator console
- Diagnostics console
- Web dashboards
- Live and replay visualization

**Technology:**
- React + TypeScript
- gRPC-Web for API communication

### 9. Extensibility Layer (`cdwl_suite/plugins/`)

**Responsibilities:**
- Plugin system for algorithms
- Simulation support
- Testing framework

**Key Components:**
- `BasePlugin`: Plugin interface
- Custom operators and retrieval algorithms

## Key Design Principles

1. **Safety First**: SAFE state overrides all actions
2. **Deterministic Replay**: Replay must match live output exactly
3. **QC Everywhere**: All products carry QC masks
4. **Complete Provenance**: All products track full provenance chain
5. **Layered Boundaries**: Strict separation of concerns
6. **Python Primary**: Core implementation in Python
7. **Minimal Stack**: Smallest practical professional stack

## Data Flow

```
Hardware → Drivers → Acquisition → Processing → Retrieval → Storage
                                              ↓
                                           API → UI
```

## Coordinate Systems

1. **Optical (Beam)**: Raw azimuth/elevation from periscope
2. **Instrument**: After boresight calibration
3. **Platform**: After platform orientation correction
4. **ENU (Earth)**: East-North-Up coordinates

## Provenance Chain

Every product carries:
- Config hash
- Calibration hash
- Operator/processing hash
- Retrieval algorithm hash
- Software version
- Timestamp

## Testing

- Unit tests: `tests/test_*.py`
- Property-based tests: Hypothesis
- Integration tests: End-to-end simulation
- API contract tests: gRPC service tests

## Configuration

- Main config: `examples/config_example.json`
- Scan plans: `examples/scan_plan_*.json`
- Calibration: `examples/calibration_example.json`

