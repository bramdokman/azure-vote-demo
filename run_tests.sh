#!/bin/bash

# Script to run tests with coverage reporting

echo "=========================================="
echo "Azure Voting App - Test Suite"
echo "=========================================="
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate 2>/dev/null || . venv/Scripts/activate 2>/dev/null || true

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

# Clear previous coverage data
rm -f .coverage
rm -rf htmlcov/

echo ""
echo "Running test suite with coverage..."
echo "=========================================="

# Run tests with coverage
pytest \
    --cov=azure-vote \
    --cov-report=term-missing \
    --cov-report=html \
    --cov-report=xml \
    --cov-fail-under=80 \
    -v

# Check exit code
TEST_EXIT_CODE=$?

echo ""
echo "=========================================="
echo "Test Summary"
echo "=========================================="

if [ $TEST_EXIT_CODE -eq 0 ]; then
    echo "✅ All tests passed!"
    echo ""
    echo "Coverage report saved to:"
    echo "  - Terminal output above"
    echo "  - HTML report: htmlcov/index.html"
    echo "  - XML report: coverage.xml"
    echo ""
    echo "To view HTML coverage report, run:"
    echo "  open htmlcov/index.html  # macOS"
    echo "  xdg-open htmlcov/index.html  # Linux"
    echo "  start htmlcov/index.html  # Windows"
else
    echo "❌ Tests failed!"
    echo "Please review the errors above and fix failing tests."
    exit $TEST_EXIT_CODE
fi

echo ""
echo "Test Categories:"
echo "  - Unit tests: pytest -m unit"
echo "  - Integration tests: pytest -m integration"
echo "  - Edge case tests: pytest -m edge"