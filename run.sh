#!/usr/bin/env bash
cd "$(dirname "$0")"
export TK_SILENCE_DEPRECATION=1
python3 app.py "$@"
