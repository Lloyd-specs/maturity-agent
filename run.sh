#!/bin/bash
# IT Maturity Gap Analyzer — Quick Launcher
# Usage: ./run.sh                    (interactive mode)
#        ./run.sh --batch sample.json (batch mode from file)

cd "$(dirname "$0")"
python3 maturity_agent.py "$@"
