#!/usr/bin/env bash
set -euo pipefail
bash "$(dirname "$0")/bootstrap_ubuntu.sh" --bridge both --bundle-exe "$@"
