
#!/usr/bin/env bash
set -euo pipefail
# Stub E2E harness: spins kind (if needed) and runs unit tests + Helm template as sanity.
kind get clusters || kind create cluster
pushd "$(dirname "$0")/.."
go test ./internal/schema -v
helm template ./helm/api-change-guardian >/dev/null
popd
echo "E2E sanity passed."
