# Sandbox - Test Methods

This directory contains test methods and experimental code for the CDWL software suite.

## Test Methods

### `test_licel_connection.py`

Tests the connection to the Licel Waverider hardware.

#### Usage

**Test import only (no hardware required):**
```bash
python sandbox/test_licel_connection.py
```

**Test with hardware connection:**
```bash
python sandbox/test_licel_connection.py --ip 192.168.1.100 --port 2055
```

**Verbose output:**
```bash
python sandbox/test_licel_connection.py --ip 192.168.1.100 --verbose
```

#### What it tests:

1. **Import Test**: Verifies Licel modules can be imported from the repository
2. **Connection Test**: Tests TCP/IP connection to Waverider hardware
3. **Configuration Test**: Tests Waverider configuration (FFT size, range)

#### Example Output:

```
============================================================
Licel Connection Test Suite
============================================================

[Test 1] Testing Licel module import...
✓ Licel modules imported successfully

[Test 2] Testing connection to 192.168.1.100:2055...
✓ Connection established
✓ Device information retrieved

[Test 3] Testing Waverider configuration...
✓ Waverider configured successfully

============================================================
✓ All tests passed!
============================================================
```

## Adding New Tests

When adding new test methods:

1. Create a new Python file in this directory
2. Follow the naming convention: `test_*.py`
3. Add a docstring describing what the test does
4. Use the logging module for output
5. Return structured results (dictionaries)
6. Add command-line argument support if needed
7. Update this README with usage instructions

