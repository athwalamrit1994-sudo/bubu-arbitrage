#!/bin/bash
# Arbitrage System - Run Script

set -e

echo "=== Arbitrage System v2.0 ==="
echo "Starting on $(date)"
echo ""

# Directory setup
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Python environment check
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 not found"
    exit 1
fi

echo "Python version: $(python3 --version)"
echo ""

# Install dependencies if needed
echo "Checking dependencies..."
python3 -c "import pydantic" 2>/dev/null || {
    echo "Installing pydantic..."
    pip3 install pydantic --break-system-packages 2>/dev/null || pip install pydantic
}

# Run the orchestrator
echo ""
echo "Starting arbitrage orchestrator..."
echo "Configuration: config.json"
echo "Log file: orchestrator.log"
echo ""
echo "Press Ctrl+C to stop"
echo ""

python3 src/orchestrator.py config.json 2>&1 | tee orchestrator.log
