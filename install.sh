#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m py_compile linux_agent.py
python3 -m unittest -v test_agent
mkdir -p "$HOME/.local/bin"
install -m 755 linux_agent.py "$HOME/.local/bin/linux-agent"
printf '%s\n' 'Installed: ~/.local/bin/linux-agent' 'Add ~/.local/bin to PATH if needed.'
