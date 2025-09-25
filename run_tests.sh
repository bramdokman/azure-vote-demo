#!/bin/bash

# Test runner script for Azure Vote Demo
# This script runs all tests with coverage reporting

set -e  # Exit on error

echo "================================================"
echo "Azure Vote Demo - Test Suite Runner"
echo "================================================"
echo ""

# Check if virtual environment exists, if not create it
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "================================================"
echo "Running Unit Tests"
echo "================================================"
pytest test_unit.py -v --tb=short -m "not integration and not edge"

echo ""
echo "================================================"
echo "Running Integration Tests"
echo "================================================"
pytest test_integration.py -v --tb=short -m "not unit and not edge"

echo ""
echo "================================================"
echo "Running Edge Case Tests"
echo "================================================"
pytest test_edge_cases.py -v --tb=short -m "not unit and not integration"

echo ""
echo "================================================"
echo "Running All Tests with Coverage Report"
echo "================================================"
pytest --cov=azure-vote \
       --cov-report=term-missing \
       --cov-report=html \
       --cov-report=xml \
       --cov-report=json \
       --cov-config=.coveragerc

echo ""
echo "================================================"
echo "Test Coverage Summary"
echo "================================================"
coverage report

echo ""
echo "================================================"
echo "Coverage Report Locations:"
echo "- HTML Report: htmlcov/index.html"
echo "- XML Report: coverage.xml"
echo "- JSON Report: coverage.json"
echo "================================================"
echo ""

# Check if coverage meets minimum threshold (80%)
coverage_percentage=$(coverage report | grep TOTAL | awk '{print $4}' | sed 's/%//')
if [ ! -z "$coverage_percentage" ]; then
    if (( $(echo "$coverage_percentage < 80" | bc -l) )); then
        echo "⚠️  WARNING: Test coverage is below 80% industry standard!"
        echo "   Current coverage: ${coverage_percentage}%"
        echo "   Please add more tests to improve coverage."
    else
        echo "✅ Test coverage meets industry standard: ${coverage_percentage}%"
    fi
fi

echo ""
echo "Test execution completed successfully!"