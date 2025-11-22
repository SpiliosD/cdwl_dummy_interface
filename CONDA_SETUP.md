# Conda Environment Setup

This guide explains how to set up the CDWL software suite using conda.

## Prerequisites

- [Miniconda](https://docs.conda.io/en/latest/miniconda.html) or [Anaconda](https://www.anaconda.com/products/distribution) installed
- Network access to GitHub (for Licel library)

## Create Environment

### Option 1: Using environment.yml (Recommended)

```bash
conda env create -f environment.yml
```

This will create a conda environment named `cdwl-suite` with all dependencies.

### Option 2: Manual Creation

```bash
# Create environment with Python 3.10.11
conda create -n cdwl-suite python=3.10.11

# Activate environment
conda activate cdwl-suite

# Install conda packages
conda install -c conda-forge numpy scipy pyserial zarr h5py grpcio grpcio-tools protobuf pydantic python-dateutil pytest pytest-asyncio hypothesis pytest-cov

# Install Licel library via pip
pip install git+https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
```

## Activate Environment

```bash
conda activate cdwl-suite
```

## Verify Installation

```python
python -c "import numpy, scipy, zarr, grpc; from Licel import Waverider; print('All dependencies installed successfully')"
```

## Update Environment

If `environment.yml` is updated:

```bash
conda env update -f environment.yml --prune
```

## Remove Environment

```bash
conda env remove -n cdwl-suite
```

## Notes

- **Python Version**: Python 3.10.11 is required because the Licel repository code is not compatible with Python 3.8
- **Licel Repository**: Must be cloned separately (not a pip-installable library). See [INSTALL_LICEL.md](INSTALL_LICEL.md) for setup instructions
- **Channels**: Uses `conda-forge` for most packages, which provides better compatibility

## After Creating Environment

After creating the conda environment, you still need to clone the Licel repository:

```bash
# Activate environment
conda activate cdwl-suite

# Clone Licel repository (in project root)
git clone https://github.com/Licel-GmbH/Licel_TCPIP_Python.git

# Install Licel's dependencies
cd Licel_TCPIP_Python
pip install -r requirements.txt
cd ..
```

## Troubleshooting

### ImportError for Licel
- Ensure Python version is 3.10.11: `python --version`
- Reinstall Licel: `pip install --force-reinstall git+https://github.com/Licel-GmbH/Licel_TCPIP_Python.git`

### Package conflicts
- Try: `conda update --all`
- Or create fresh environment: `conda env remove -n cdwl-suite && conda env create -f environment.yml`

