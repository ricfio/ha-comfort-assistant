#!/usr/bin/env bash
set -euo pipefail

# Ambiente Python
python -m venv --clear .venv
.venv/bin/python -m pip install -r requirements_test.txt

# Claude Code
sudo chown -R vscode:vscode /home/vscode/.claude
npm install -g @anthropic-ai/claude-code
