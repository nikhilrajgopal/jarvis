#!/bin/zsh
# Double-click to start Jarvis. Close this window to stop it.
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
(sleep 1.5; open -a "Google Chrome" http://localhost:4747) &
exec .venv/bin/python -u server.py
