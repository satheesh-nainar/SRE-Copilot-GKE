#!/usr/bin/env bash
#
# build_validate_local.sh (v2.1)
#
# Robust repo root detection:
# - Honors SERVICES_DIR if provided
# - Else honors REPO_ROOT if provided (and has /services)
# - Else tries PWD, script dir, then their parents
#
set -Eeuo pipefail

# --- paths & auto-detect ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CANDIDATES=()

# 1) explicit SERVICES_DIR wins
if [[ -n "${SERVICES_DIR:-}" ]]; then
  REPO_ROOT="$(cd "$(dirname "${SERVICES_DIR}")" && pwd)"
else
  # 2) explicit REPO_ROOT if it contains services/
  if [[ -n "${REPO_ROOT:-}" && -d "${REPO_ROOT}/services" ]]; then
    true
  else
    # 3) try PWD, script dir, and their parents
    CANDIDATES+=( "$PWD" "$SCRIPT_DIR" "$(dirname "$PWD")" "$(dirname "$SCRIPT_DIR")" )
    for cand in "${CANDIDATES[@]}"; do
      if [[ -d "${cand}/services" ]]; then
        REPO_ROOT="$(cd "${cand}" && pwd)"
        break
      fi
    done
    # 4) fallback: if still empty, use script dir
    REPO_ROOT="${REPO_ROOT:-$SCRIPT_DIR}"
  fi
  SERVICES_DIR="${SERVICES_DIR:-${REPO_ROOT}/services}"
fi

REGISTRY="${REGISTRY:-}"
BUILD_NO_CACHE="false"
DO_SCAN="false"
DO_PUSH="false"
USE_COMPOSE="false"
RUN_ONLY="false"
CLEANUP="false"
TIMEOUT="${TIMEOUT:-90}"
VERBOSE="false"
DOCTOR="false"
TRACE="false"

log()  { echo -e "[$(date +%H:%M:%S)] $*"; }
vlog() { [[ "$VERBOSE" == "true" ]] && echo -e "[$(date +%H:%M:%S)] $*"; }
die()  { echo -e "❌ $*" >&2; exit 1; }

need_tool() {
  local bin="$1"
  command -v "$bin" >/dev/null 2>&1 || die "Required tool '$bin' is not installed or not in PATH."
}

rand_port() {
  if command -v python3 >/dev/null 2>&1; then py=python3
  elif command -v python >/dev/null 2>&1; then py=python
  else echo "0"; return 0
  fi
  "$py" - <<'PY'
import socket
s = socket.socket()
s.bind(('',0))
print(s.getsockname()[1])
s.close()
PY
}

parse_exposed_port() {
  local dockerfile="$1"
  local port
  port="$(grep -iE '^\s*EXPOSE\s+' "$dockerfile" | head -n1 | sed -E 's/^\s*EXPOSE\s+//I' | awk '{print $1}' | sed 's/\/.*$//')"
  [[ -z "${port}" ]] && echo "8080" || echo "${port}"
}

detect_service_name() {
  local dockerfile="$1"
  local dir; dir="$(dirname "$dockerfile")"
  basename "$(dirname "$dir")"
}

free_port_or_die() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    lsof -i :"$port" >/dev/null 2>&1 && die "Host port $port is already in use."
  elif command -v ss >/dev/null 2>&1; then
    ss -tuln | awk '{print $5}' | grep -E ":$port$" >/dev/null 2>&1 && die "Host port $port is already in use."
  elif command -v netstat >/dev/null 2>&1; then
    netstat -an | grep -E ":$port[^0-9]" >/dev/null 2>&1 && die "Host port $port is already in use."
  fi
}

probe_service() {
  local base_url="$1"
  local timeout="$2"
  local endpoints=(/healthz /readyz /livez /metrics /)
  local end_ts=$(( $(date +%s) + timeout ))
  while (( $(date +%s) < end_ts )); do
    for ep in "${endpoints[@]}"; do
      if curl -fsS --max-time 3 "${base_url}${ep}" >/dev/null 2>&1; then
        echo "$ep"; return 0
      fi
    done
    sleep 2
  done
  return 1
}

print_env() {
  cat <<EOF
🔧 Environment
- PWD            : $(pwd)
- SCRIPT_DIR     : ${SCRIPT_DIR}
- REPO_ROOT      : ${REPO_ROOT}
- SERVICES_DIR   : ${SERVICES_DIR}
- Docker version : $(docker --version 2>/dev/null || echo "docker not found")
- Compose        : $(docker compose version 2>/dev/null || echo "compose not found")
- curl           : $(command -v curl >/dev/null 2>&1 && echo "ok" || echo "missing")
- python         : $(command -v python3 >/dev/null 2>&1 && echo "python3" || (command -v python >/dev/null 2>&1 && echo "python" || echo "missing"))
EOF
}

doctor_mode() {
  log "Running doctor checks..."
  print_env
  command -v docker >/dev/null 2>&1 || die "Docker is not installed."
  docker info >/dev/null 2>&1 || die "Docker daemon is not running or you don't have permission to talk to it."
  [[ -d "$SERVICES_DIR" ]] || die "SERVICES_DIR '$SERVICES_DIR' does not exist. If your repo root is elsewhere, set: export REPO_ROOT=/path/to/SRE-Copilot-GKE"
  mapfile -t dfs < <(find "${SERVICES_DIR}" -mindepth 2 -maxdepth 3 -type f -name Dockerfile | sort || true)
  if [[ ${#dfs[@]} -eq 0 ]]; then
    die "No Dockerfiles under ${SERVICES_DIR}. Expected: services/<service>/Dockerfile"
  fi
  log "Found Dockerfiles:"
  printf ' - %s\n' "${dfs[@]}"
  log "Doctor checks passed. Try: ./build_validate_local.sh --verbose"
}

usage() {
  cat <<'EOF'
Usage: ./build_validate_local.sh [options] [service1 service2 ...]
Options:
  --scan              Run Trivy vulnerability scan (if installed)
  --nocache           Build without Docker layer cache
  --push              docker push to $REGISTRY (set REGISTRY env var)
  --registry REG      Override image registry
  --compose           Use docker compose to run all services
  --run-only          Skip builds; only (re)run and validate containers
  --cleanup           Stop & remove containers after validation
  --timeout SEC       Health probe timeout (default: 90)
  --verbose           Verbose logs
  --trace             Bash xtrace (debug)
  --doctor            Run diagnostics
  --help              Show this help
Environment overrides:
  REPO_ROOT=/path/to/SRE-Copilot-GKE
  SERVICES_DIR=/path/to/SRE-Copilot-GKE/services
EOF
}

REGISTRY="${REGISTRY:-}"
SERVICES_FILTER=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --scan) DO_SCAN="true"; shift;;
    --nocache) BUILD_NO_CACHE="true"; shift;;
    --push) DO_PUSH="true"; shift;;
    --registry) REGISTRY="$2"; shift 2;;
    --compose) USE_COMPOSE="true"; shift;;
    --run-only) RUN_ONLY="true"; shift;;
    --cleanup) CLEANUP="true"; shift;;
    --timeout) TIMEOUT="$2"; shift 2;;
    --verbose) VERBOSE="true"; shift;;
    --trace) TRACE="true"; shift;;
    --doctor) DOCTOR="true"; shift;;
    --help|-h) usage; exit 0;;
    -*) die "Unknown option: $1";;
    *) SERVICES_FILTER+=("$1"); shift;;
  esac
done

[[ "$TRACE" == "true" ]] && set -x
need_tool docker
need_tool curl

if [[ "$DOCTOR" == "true" ]]; then
  doctor_mode; exit 0
fi

if ! docker info >/dev/null 2>&1; then
  die "Docker daemon not reachable. Start Docker Desktop / service first."
fi

vlog "Scanning for Dockerfiles under ${SERVICES_DIR} ..."
mapfile -t DOCKERFILES < <(find "${SERVICES_DIR}" -mindepth 2 -maxdepth 3 -type f -name Dockerfile | sort || true)

if [[ ${#DOCKERFILES[@]} -eq 0 ]]; then
  print_env
  die "No Dockerfiles found under ${SERVICES_DIR}. Run with --doctor for help."
fi

declare -a SERVICES=()
declare -A SERVICE_DF=()
declare -A SERVICE_PORT=()

for df in "${DOCKERFILES[@]}"; do
  svc="$(detect_service_name "$df")"
  if [[ ${#SERVICES_FILTER[@]} -gt 0 ]]; then
    match="false"
    for f in "${SERVICES_FILTER[@]}"; do
      [[ "$svc" == "$f" ]] && match="true"
    done
    [[ "$match" == "false" ]] && continue
  fi
  SERVICES+=("$svc")
  SERVICE_DF["$svc"]="$df"
  SERVICE_PORT["$svc"]="$(parse_exposed_port "$df")"
done

if [[ ${#SERVICES[@]} -eq 0 ]]; then
  echo "No services matched the filter: ${SERVICES_FILTER[*]}"
  echo "Available services:"
  for df in "${DOCKERFILES[@]}"; do
    echo " - $(detect_service_name "$df")"
  done
  exit 1
fi

log "Discovered services: ${SERVICES[*]}"

build_service() {
  local svc="$1"
  local df="${SERVICE_DF[$svc]}"
  local context_dir; context_dir="$(dirname "$df")"
  local tag_local="sre-copilot/${svc}:local"
  local tag_remote=""; [[ -n "$REGISTRY" ]] && tag_remote="${REGISTRY}/${svc}:local"
  local no_cache_flag=(); [[ "$BUILD_NO_CACHE" == "true" ]] && no_cache_flag=(--no-cache)

  log "🐳 Building $svc from $context_dir (EXPOSE ${SERVICE_PORT[$svc]}) ..."
  if docker buildx version >/dev/null 2>&1; then
    docker buildx build "${context_dir}" -f "${df}" \
      -t "${tag_local}" ${tag_remote:+-t "${tag_remote}"} \
      --build-arg COMMIT_SHA="${COMMIT_SHA:-local}" \
      --build-arg BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
      --load "${no_cache_flag[@]}"
  else
    docker build "${context_dir}" -f "${df}" \
      -t "${tag_local}" \
      --build-arg COMMIT_SHA="${COMMIT_SHA:-local}" \
      --build-arg BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
      "${no_cache_flag[@]}"
    [[ -n "$tag_remote" ]] && docker tag "${tag_local}" "${tag_remote}"
  fi

  if [[ "$DO_SCAN" == "true" ]]; then
    if command -v trivy >/dev/null 2>&1; then
      log "🔎 Trivy scan ${tag_local}"
      trivy image --exit-code 0 --severity CRITICAL,HIGH "${tag_local}" || true
    else
      log "⚠️  Trivy not installed; skipping scan for ${svc}"
    fi
  fi

  if [[ "$DO_PUSH" == "true" && -n "$REGISTRY" ]]; then
    log "⬆️  Pushing ${tag_remote}"
    docker push "${tag_remote}"
  fi
}

if [[ "$RUN_ONLY" != "true" ]]; then
  for svc in "${SERVICES[@]}"; do
    build_service "$svc"
  done
else
  log "Skipping build phase (run-only)."
fi

declare -A SERVICE_CONT=()
declare -A SERVICE_HOSTPORT=()
declare -A SERVICE_IMAGE=()

run_single() {
  local svc="$1"
  local port="${SERVICE_PORT[$svc]}"
  local host_port; host_port="$(rand_port)"
  [[ "$host_port" == "0" ]] && host_port="$(( 20000 + RANDOM % 10000 ))"
  free_port_or_die "$host_port"

  local image="sre-copilot/${svc}:local"
  SERVICE_IMAGE["$svc"]="$image"

  local -a envs=( -e DEMO_MODE=1 )
  local -a args=()

  if [[ "$svc" == "control-plane" ]]; then
    envs+=( -e DATABASE_URL="sqlite:////tmp/copilot.db" )
  fi

  local name="sre-${svc}-local"
  docker rm -f "$name" >/dev/null 2>&1 || true
  log "▶️  Running $svc → http://127.0.0.1:${host_port} (container port ${port})"
  local cid
  cid="$(docker run -d --name "$name" -p "${host_port}:${port}" "${envs[@]}" "$image" "${args[@]}" || true)"
  [[ -z "$cid" ]] && die "Failed to start container for ${svc} (image: ${image})."

  SERVICE_CONT["$svc"]="$name"
  SERVICE_HOSTPORT["$svc"]="$host_port"

  local base_url="http://127.0.0.1:${host_port}"
  if ep=$(probe_service "$base_url" "$TIMEOUT"); then
    log "✅ ${svc} healthy at ${base_url}${ep}"
  else
    log "❌ ${svc} did not become healthy within ${TIMEOUT}s"
    log "---- docker logs (${svc}) ----"
    docker logs --tail=200 "$name" || true
    return 1
  fi
}

compose_mode() {
  local tmpdir; tmpdir="$(mktemp -d)"
  local compose="${tmpdir}/docker-compose.yml"
  log "🧩 Generating compose file: ${compose}"

  {
    echo "services:"
    for svc in "${SERVICES[@]}"; do
      local image="sre-copilot/${svc}:local"
      local cport="${SERVICE_PORT[$svc]}"
      local hport; hport="$(rand_port)"; [[ "$hport" == "0" ]] && hport="$(( 20000 + RANDOM % 10000 ))"
      SERVICE_HOSTPORT["$svc"]="$hport"
      SERVICE_IMAGE["$svc"]="$image"
      echo "  ${svc}:"
      echo "    image: ${image}"
      echo "    container_name: sre-${svc}-local"
      echo "    ports: [ \"${hport}:${cport}\" ]"
      echo "    environment:"
      echo "      - DEMO_MODE=1"
      if [[ "$svc" == "control-plane" ]]; then
        echo "      - DATABASE_URL=sqlite:////tmp/copilot.db"
      fi
    done
  } > "$compose"

  log "🚀 docker compose up -d"
  (cd "$tmpdir" && docker compose up -d)

  local failed=0
  for svc in "${SERVICES[@]}"; do
    local base_url="http://127.0.0.1:${SERVICE_HOSTPORT[$svc]}"
    if ep=$(probe_service "$base_url" "$TIMEOUT"); then
      log "✅ ${svc} healthy at ${base_url}${ep}"
    else
      log "❌ ${svc} did not become healthy within ${TIMEOUT}s"
      log "---- logs (${svc}) ----"
      docker logs --tail=200 "sre-${svc}-local" || true
      failed=1
    fi
  done

  if [[ "$CLEANUP" == "true" ]]; then
    log "🧹 Stopping compose stack"
    (cd "$tmpdir" && docker compose down -v || true)
  else
    log "ℹ️  Leaving compose stack running. To stop: docker compose -f '${compose}' down -v"
  fi

  return $failed
}

run_and_validate() {
  if [[ "$USE_COMPOSE" == "true" ]] && docker compose version >/dev/null 2>&1; then
    compose_mode; return $?
  fi

  local failed=0
  for svc in "${SERVICES[@]}"; do
    if ! run_single "$svc"; then failed=1; fi
  done

  if [[ "$CLEANUP" == "true" ]]; then
    log "🧹 Cleaning up containers"
    for svc in "${SERVICES[@]}"; do
      docker rm -f "${SERVICE_CONT[$svc]}" >/dev/null 2>&1 || true
    done
  else
    log "ℹ️  Containers left running:"
    for svc in "${SERVICES[@]}"; do
      printf "   - %-24s → http://127.0.0.1:%-5s  (%s)\n" "$svc" "${SERVICE_HOSTPORT[$svc]}" "${SERVICE_CONT[$svc]}"
    done
  fi

  return $failed
}

log "SRE-Copilot: Build & Validate (local) v2.1"
vlog "Repo root auto-detected. Override with REPO_ROOT=/path/to/repo or SERVICES_DIR=/path/to/repo/services"
run_and_validate
