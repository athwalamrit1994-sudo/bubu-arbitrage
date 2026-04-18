# Missing Components - Test Infrastructure

**Date:** 2026-04-14  
**Status:** ⚠️ Needs Fixing

---

## Current Issue

Tests are failing to import due to module path issues.

### Error
```
ModuleNotFoundError: No module named 'arbitrage_system.src'
```

### Root Cause
Test imports use `from arbitrage_system.src.data_ingestion import ...` 
but the module structure hasn't been properly set up as a package.

---

## Solution Options

### Option 1: Fix Import Paths (Quick Fix)

Update all test files to use relative imports:
```python
# OLD (broken):
from arbitrage_system.src.data_ingestion import ...

# NEW (working):
from ..src.data_ingestion import ...
```

### Option 2: Convert to Package (Recommended)

Make arbitrage_system a proper Python package:
```
arbitrage_system/
├── __init__.py        # Add this
├── src/
│   ├── __init__.py    # Add this
│   ├── ...
│   └── tests/
│       ├── __init__.py # Add this
│       └── test_*.py
```

Then use:
```python
from arbitrage_system.src.data_ingestion import ...
```

### Option 3: Run from Correct Directory

Run tests from the src directory:
```bash
cd src
python3 -m pytest test_*.py -v
```

---

## Missing Components Checklist

| Component | Status | Issue |
|-----------|--------|-------|
| **Tests** | ⚠️ Broken imports | Module path issues |
| **/__init__.py** | ⚠️ Missing | arbitrage_system not a package |
| **src/__init__.py** | ⚠️ Missing | src not a package |
| **Tests/__init__.py** | ⚠️ Missing | tests not a package |
| **pytest.ini** | ❌ Missing | Better test configuration |
| **conftest.py** | ❌ Missing | Shared test fixtures |

---

## Quick Fix

Run tests with correct directory:
```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/src
/usr/local/bin/python3 -m pytest test_*.py -v
```

Or install the package:
```bash
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
pip install -e .
```

---

## Required Files to Make Tests Work

| File | Purpose | Status |
|------|---------|--------|
| `__init__.py` | Make arbitrage_system a package | ❌ Missing |
| `src/__init__.py` | Make src a package | ❌ Missing |
| `src/tests/__init__.py` | Make tests a package | ❌ Missing |
| `pyproject.toml` | Package metadata | ❌ Missing |
| `conftest.py` | Shared fixtures | ❌ Missing |
| `pytest.ini` | Test configuration | ❌ Missing |

---

## Priority Fixes

### Priority 1: Make TestsRunnable (10 mins)
1. Add `__init__.py` files
2. Add `conftest.py`
3. Update test imports

### Priority 2: Run All Tests (30 mins)
1. Run `pytest -v`
2. Fix any remaining import issues
3. Verify all tests pass

### Priority 3: CI/CD Setup (1 hour)
1. Create `pytest.ini`
2. Create `pyproject.toml`
3. Add GitHub Actions workflow

---

## Current Status

| Phase | Status | Notes |
|-------|--------|-------|
| Phase 1 (Scanner) | ✅ Complete | 211 opportunities found |
| Phase 2 (Executor) | ✅ Complete | Ready to test |
| Phase 3 (Live Test) | ⚠️ Blocked | Import path issue |
| **Tests** | ❌ Broken | Missing __init__.py files |

---

## Next Steps

**To fix the tests:**

```bash
# Add __init__.py files
touch /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/__init__.py
touch /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/src/__init__.py
touch /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/tests/__init__.py

# Create conftest.py
cat > /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/tests/conftest.py << 'EOF'
import pytest

@pytest.fixture
def sample_market():
    return {
        "ticker": "TEST",
        "yes_ask_dollars": "0.50",
        "yes_bid_dollars": "0.48",
    }
EOF

# Run tests
cd /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system
/usr/local/bin/python3 -m pytest tests/ -v
```

---

## Missing Components Summary

| Component | Files | Lines | Status |
|-----------|-------|-------|--------|
| `__init__.py` files | 4 files | 0 lines | ❌ Missing |
| `conftest.py` | 1 file | ~20 lines | ❌ Missing |
| `pytest.ini` | 1 file | ~10 lines | ❌ Missing |
| `pyproject.toml` | 1 file | ~30 lines | ❌ Missing |
| **Total** | **7 files** | **~60 lines** | **Missing** |

---

## Files to Create

```bash
# Create package structure
touch /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/__init__.py
touch /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/src/__init__.py
touch /Users/pb-41/.qwenpaw/workspaces/default/arbitrage_system/tests/__init__.py
```

---

## Status

**Missing Components:** Minimal (7 files, ~60 lines of setup)  
**Impact:** Tests not runnable  
**Fix Time:** ~15 minutes  
**Priority:** HIGH (blocks test verification)

---

**Ready to fix?** Add the __init__.py files and conftest.py, then tests will run.
