# Coherent Doppler Wind Lidar (CDWL) Software Suite

A complete software suite for coherent Doppler wind lidar systems with deterministic acquisition, real-time signal processing, wind retrieval, and comprehensive visualization.

## Architecture

The system follows a strict layered architecture:

1. **Device/Driver Layer** - Hardware drivers (laser, periscope, DAQ, timing)
2. **Acquisition Layer** - Shot/frame conversion and timing alignment
3. **Signal Processing Layer** - IQ calibration, FFT, Doppler estimation
4. **Wind Retrieval Layer** - DBS, VAD, RHI, PPI, volumetric modes
5. **Control & Orchestration Layer** - FSM, scan scheduler, run manager
6. **Data Model & Storage Layer** - Zarr/HDF5 storage with provenance
7. **External API Layer** - gRPC + Protobuf services
8. **Visualization Layer** - React + TypeScript UI
9. **Extensibility Layer** - Plugin system, simulators, tests

## Installation

### Prerequisites

- **Python 3.10.11 or higher** (required for Licel Waverider support)
- Git (for cloning Licel repository)

### Python Backend

1. **Clone the Licel repository** (see [INSTALL_LICEL.md](INSTALL_LICEL.md)):
   ```bash
   git clone https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
   # Or place it in external/ directory
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Install Licel's dependencies:**
   ```bash
   cd Licel_TCPIP_Python
   pip install -r requirements.txt
   cd ..
   ```

### Using Conda

```bash
conda env create -f environment.yml
conda activate cdwl-suite
# Then clone Licel repository as described above
```

### TypeScript Frontend

```bash
cd ui
npm install
npm run dev
```

## Usage

### Starting the Backend Services

```bash
python -m cdwl_suite.main
```

### Starting the UI

```bash
cd ui
npm run dev
```

## Key Features

- **Safety-first FSM** with hard SAFE state
- **Deterministic replay** - replay matches live output exactly
- **Complete provenance** - all products carry full provenance chains
- **QC everywhere** - quality control masks on all products
- **Cross-platform** - Python backend, web-based UI
- **Extensible** - plugin system for algorithms and processing

## License

[Specify your license]

