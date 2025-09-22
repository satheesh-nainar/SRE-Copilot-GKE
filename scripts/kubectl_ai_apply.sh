#!/usr/bin/env bash
#
# scripts/kubectl_ai_apply.sh
#
# Purpose:
#   - Explain a rendered manifest (or directory of manifests) in natural language
#     using kubectl-ai if available (optional), otherwise a heuristic summary.
#   - Show 'kubectl diff' against the live cluster.
#   - Require explicit approval to apply (APPROVED=true env var or --approve flag).
#
# Usage:
#   scripts/kubectl_ai_apply.sh -f <file|dir> [--namespace ns] [--context ctx] [--server-side] [--approve]
#
set -euo pipefail

FILE_OR_DIR=""
NAMESPACE=""
KCTX=""
SERVER_SIDE=false
APPROVE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -f|--file) FILE_OR_DIR="$2"; shift 2 ;;
    -n|--namespace) NAMESPACE="$2"; shift 2 ;;
    --context) KCTX="$2"; shift 2 ;;
    --server-side) SERVER_SIDE=true; shift ;;
    --approve) APPROVE=true; shift ;;
    -h|--help)
      cat <<EON
Usage: $0 -f <file|dir> [--namespace ns] [--context ctx] [--server-side] [--approve]
Requires explicit approval (APPROVED=true or --approve) to apply.
EON
      exit 0
      ;;
    *) echo "Unknown arg: $1"; exit 2 ;;
  esac
done

if [[ -z "$FILE_OR_DIR" || ! -e "$FILE_OR_DIR" ]]; then
  echo "Provide -f <file|dir> pointing to valid manifests"; exit 3
fi

# kubectl arg assembly
KUBECTL_ARGS=()
[[ -n "$NAMESPACE" ]] && KUBECTL_ARGS+=( -n "$NAMESPACE" )
[[ -n "$KCTX" ]] && KUBECTL_ARGS+=( --context "$KCTX" )

echo "────────────────────────────────────────────────────────"
echo "🧠 EXPLAIN (kubectl-ai -> optional)"
echo "────────────────────────────────────────────────────────"
if command -v kubectl-ai >/dev/null 2>&1; then
  echo "(kubectl-ai present) Summarizing changes..."
  kubectl-ai explain -f "$FILE_OR_DIR" || true
else
  echo "(kubectl-ai not found) Heuristic summary:"
  # naive heuristic: list kinds and names
  if [ -d "$FILE_OR_DIR" ]; then
    grep -R "kind:\|name:" -n "$FILE_OR_DIR" | sed -E 's/.*kind: (.*)/Kind: \1/g' | head -n 50 || true
  else
    grep "kind:\|name:" -n "$FILE_OR_DIR" | sed -E 's/.*kind: (.*)/Kind: \1/g' | head -n 50 || true
  fi
fi

echo
echo "────────────────────────────────────────────────────────"
echo "🔍 DIFF (kubectl diff)"
echo "────────────────────────────────────────────────────────"
DIFF_ARGS=( diff "${KUBECTL_ARGS[@]}" -f "$FILE_OR_DIR" )
if $SERVER_SIDE; then DIFF_ARGS+=( --server-side --field-manager=sre-copilot ); fi
kubectl "${DIFF_ARGS[@]}" || true

if ! $APPROVE && [[ "${APPROVED:-false}" != "true" ]]; then
  echo
  echo "❌ Not applying: approval is required. Re-run with --approve or env APPROVED=true"
  exit 0
fi

echo
echo "────────────────────────────────────────────────────────"
echo "🚀 APPLY (kubectl apply)"
echo "────────────────────────────────────────────────────────"
APPLY_ARGS=( apply "${KUBECTL_ARGS[@]}" -f "$FILE_OR_DIR" )
if $SERVER_SIDE; then APPLY_ARGS+=( --server-side --force-conflicts --field-manager=sre-copilot ); fi
kubectl "${APPLY_ARGS[@]}"
echo "Done."
