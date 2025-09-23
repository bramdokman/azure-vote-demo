#!/bin/bash

echo "Running MyPy type checking..."
echo "=============================="

# Run basic type checking
echo -e "\n1. Basic type checking:"
python -m mypy azure-vote/

# Run strict type checking
echo -e "\n2. Strict type checking:"
python -m mypy azure-vote/ --strict

# Run with verbose output
echo -e "\n3. Type checking with details:"
python -m mypy azure-vote/ --show-error-context --show-column-numbers

echo -e "\n=============================="
echo "Type checking complete!"