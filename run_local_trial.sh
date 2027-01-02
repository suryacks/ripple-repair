#!/usr/bin/env bash
# Free local trial, from Git Bash. Waits for and holds the machine-wide GPU lock.
# Usage: ./run_local_trial.sh --tries 1 --out runs/local
cmd="$(cygpath -w "$(cd "$(dirname "$0")" && pwd)")\\local_trial.cmd"
export MSYS_NO_PATHCONV=1
exec wsl.exe -d Ubuntu-24.04 --cd /mnt/c --exec flock /tmp/gpu.lock /mnt/c/Windows/System32/cmd.exe /c "$cmd" "$@"
