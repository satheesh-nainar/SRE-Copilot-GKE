#!/usr/bin/env bash
set -euo pipefail
IMG="${1:-busybox:latest}"
trivy image --format json --quiet "$IMG" | jq .
