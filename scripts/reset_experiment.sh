#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Stateless application: verify only; no raw data or runtime files are deleted.
exec .venv/bin/python -m scripts.server_control verify-fixture "$@"
