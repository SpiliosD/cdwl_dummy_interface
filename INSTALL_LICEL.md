# Installing Licel Waverider Repository

The CDWL software suite uses the **Licel Waverider 250MHz** DAQ system, which requires the Licel TCP/IP Python repository code.

## Installation

### Prerequisites
- **Python 3.10.11 or higher** (Python 3.8 is NOT compatible)
- Network connection to the Licel Waverider device
- Git installed

### Setup Licel Repository

The Licel repository contains code (not an installable library) that must be cloned and made available to Python.

#### Option 1: Clone in Project Root (Recommended)

1. **Clone the repository in the project root:**
   ```bash
   cd /path/to/cdwl_dummy_interface
   git clone https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
   ```

2. **Install Licel's dependencies:**
   ```bash
   cd Licel_TCPIP_Python
   pip install -r requirements.txt
   cd ..
   ```

The DAQ driver will automatically find the repository at `./Licel_TCPIP_Python`.

#### Option 2: Clone in External Directory

1. **Clone to external directory:**
   ```bash
   cd /path/to/cdwl_dummy_interface
   mkdir -p external
   cd external
   git clone https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
   cd ..
   ```

2. **Install Licel's dependencies:**
   ```bash
   cd external/Licel_TCPIP_Python
   pip install -r requirements.txt
   cd ../..
   ```

#### Option 3: Clone in Home Directory

1. **Clone to home directory:**
   ```bash
   cd ~
   git clone https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
   ```

2. **Install Licel's dependencies:**
   ```bash
   cd Licel_TCPIP_Python
   pip install -r requirements.txt
   ```

#### Option 4: Add to PYTHONPATH

1. **Clone anywhere:**
   ```bash
   git clone https://github.com/Licel-GmbH/Licel_TCPIP_Python.git /path/to/Licel_TCPIP_Python
   ```

2. **Add to PYTHONPATH:**
   ```bash
   export PYTHONPATH="/path/to/Licel_TCPIP_Python:$PYTHONPATH"
   ```

   Or add to your shell profile (`.bashrc`, `.zshrc`, etc.):
   ```bash
   echo 'export PYTHONPATH="/path/to/Licel_TCPIP_Python:$PYTHONPATH"' >> ~/.bashrc
   ```

3. **Install Licel's dependencies:**
   ```bash
   cd /path/to/Licel_TCPIP_Python
   pip install -r requirements.txt
   ```

### Verify Installation

```python
from Licel import Waverider
# Should not raise ImportError
```

Or test from command line:
```bash
python -c "from Licel import Waverider; print('Licel repository found successfully')"
```

## Configuration

The DAQ driver requires the following configuration parameters:

```json
{
  "daq": {
    "ip_address": "192.168.1.100",  // IP address of Waverider
    "port": 50000,                   // TCP port (default: 50000)
    "device": "TR40-160",           // Device identifier
    "fft_size": 1024,               // FFT size for power spectrum
    "range_bins": 1000              // Number of range bins
  }
}
```

## Documentation

- **GitHub Repository:** https://github.com/Licel-GmbH/Licel_TCPIP_Python.git
- **Licel Documentation:** https://licel-gmbh.github.io/Licel_TCPIP_Python/
- **Licel Software:** https://licel.com/soft_tcp.html

## Example Usage

See `examples/config_waverider.json` for a complete configuration example.

## Repository Structure

After cloning, the repository should have this structure:
```
Licel_TCPIP_Python/
├── Licel/
│   ├── __init__.py
│   ├── Waverider.py  (or similar)
│   └── ...
├── requirements.txt
├── waverider_example.py
└── README.md
```

## Troubleshooting

### ImportError: No module named 'Licel'
- **Check repository location:** The DAQ driver looks for the repository in:
  1. `./Licel_TCPIP_Python` (project root)
  2. `./external/Licel_TCPIP_Python`
  3. `~/Licel_TCPIP_Python` (home directory)
  4. Any path in `PYTHONPATH`
- **Verify Python version:** Must be 3.10.11+ (`python --version`)
- **Check repository structure:** Ensure `Licel/` directory exists in the cloned repository
- **Manual path:** If repository is elsewhere, add it to `PYTHONPATH` or modify `cdwl_suite/drivers/daq.py` to include your path

### Connection errors
- Verify IP address and port in configuration
- Check network connectivity to Waverider device
- Ensure Waverider is powered on and accessible

### Device not found
- Verify device identifier matches your hardware
- Check Licel documentation for correct device names

### Python version errors
- **Python 3.8:** The Licel code requires Python 3.10.11+. Upgrade Python or use a virtual environment with the correct version
- **Version check:** `python --version` should show 3.10.11 or higher

