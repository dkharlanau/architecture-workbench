#!/bin/sh
set -eu
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
cd "$(dirname "$0")"
mkdir -p .workbench
echo "Checking the labs and rebuilding the decision inventory…"
if python3 -B tools/workbench.py cycle > .workbench/checks.log 2>&1; then
    tail -3 .workbench/checks.log
    open .workbench/index.html
else
    tail -20 .workbench/checks.log
    echo "See $PWD/.workbench/checks.log for details." >&2
    exit 1
fi
