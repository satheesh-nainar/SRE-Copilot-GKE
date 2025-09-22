#!/usr/bin/env bash
set -euo pipefail

### CONFIG (override via env)
PROJECT_ID="${PROJECT_ID:-adept-vine-472308-s8}"
REGION="${REGION:-us-central1}"
CLUSTER_NAME="${CLUSTER_NAME:-gke-autopilot-sre}"
AR_REPO="${AR_REPO:-sre-copilot}"
NAMESPACE="${NAMESPACE:-agent-system}"
GIT_SHA="${GIT_SHA:-$(git rev-parse --short=12 HEAD)}"
# Feature toggle (can be ENABLE_ADMISSION_POLICY=true to opt-in if supported)
ENABLE_ADMISSION_POLICY="${ENABLE_ADMISSION_POLICY:-false}"

# --- Low-footprint & overlays ---
LOW_FOOTPRINT="${LOW_FOOTPRINT:-false}"
VALUES_LOW_FP_FILE="${VALUES_LOW_FP_FILE:-deploy/envs/dev/values-low-footprint.yaml}"
FEATURES_OFF="${FEATURES_OFF:-false}"
FEATURES_OFF_FILE="${FEATURES_OFF_FILE:-values-features-off.yaml}"
TUNING_OVERLAY="${TUNING_OVERLAY:-false}"
TUNING_OVERLAY_FILE="${TUNING_OVERLAY_FILE:-values-tuning.yaml}"
HELM_FORCE="${HELM_FORCE:-false}"

# Traffic generator defaults
TG_RATE_QPS="${TG_RATE_QPS:-2}"            # requests per second
TG_DURATION_SEC="${TG_DURATION_SEC:-0}"    # 0 = run until stopped
TG_PF_LOCALPORT="${TG_PF_LOCALPORT:-18080}"

# Services to build
SERVICES=(control-plane api-change-guardian perf-capacity-optimizer cluster-maintenance-concierge security-sentinel)

# Workload Identity mappings (KSA:GSA)
WI_MAP=(
  "perf-capacity-optimizer:perf-capacity-optimizer"
  "cluster-maintenance-concierge:cluster-maintenance-concierge"
  "security-sentinel:security-sentinel"
)

CONTROL_PLANE_KSA="control-plane"
API_CHANGE_GUARDIAN_KSA="api-change-guardian"

### Helpers
log(){ echo -e "\033[1;36m[+] $*\033[0m"; }
warn(){ echo -e "\033[1;33m[!] $*\033[0m"; }
err(){ echo -e "\033[1;31m[✖] $*\033[0m"; }
die(){ err "$*"; exit 1; }
need(){ command -v "$1" >/dev/null 2>&1 || die "Missing: $1"; }
gsa_email(){ echo "$1@${PROJECT_ID}.iam.gserviceaccount.com"; }
note(){ echo -e "\033[1;34m[i] $*\033[0m"; }

wait_for_gsa() {
  local gsa="$1"
  for i in {1..10}; do
    if gcloud iam service-accounts describe "$gsa" --project "$PROJECT_ID" >/dev/null 2>&1; then
      return 0
    fi
    log "Waiting for GSA $gsa to propagate… ($i/10)"
    sleep 5
  done
  die "Timed out waiting for GSA $gsa"
}

grant_role() {
  local gsa="$1" role="$2"
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:${gsa}" \
    --role="${role}" >/dev/null
  log "Granted ${role} → ${gsa}"
}

revoke_role() {
  local gsa="$1" role="$2"
  gcloud projects remove-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:${gsa}" \
    --role="${role}" >/dev/null || true
  log "Revoked ${role} ← ${gsa}"
}

### Actions
setup_wi() {
  need gcloud; need kubectl
  kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

  # Base KSAs (no WI by default)
  for ksa in "$CONTROL_PLANE_KSA" "$API_CHANGE_GUARDIAN_KSA"; do
    kubectl create sa "$ksa" -n "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
  done

  # WI-enabled agents
  for pair in "${WI_MAP[@]}"; do
    KSA="${pair%%:*}"
    GSA="${pair##*:}"
    kubectl create sa "$KSA" -n "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

    if ! gcloud iam service-accounts describe "$(gsa_email "$GSA")" --project "$PROJECT_ID" >/dev/null 2>&1; then
      log "Creating GSA $(gsa_email "$GSA")"
      gcloud iam service-accounts create "$GSA" --project "$PROJECT_ID" \
        --display-name="SRE Copilot $GSA"
      wait_for_gsa "$(gsa_email "$GSA")"
    else
      log "GSA $(gsa_email "$GSA") already exists."
    fi

    case "$GSA" in
      perf-capacity-optimizer) grant_role "$(gsa_email "$GSA")" roles/monitoring.viewer ;;
      cluster-maintenance-concierge)
        grant_role "$(gsa_email "$GSA")" roles/container.viewer
        grant_role "$(gsa_email "$GSA")" roles/compute.viewer
        ;;
      security-sentinel)
        grant_role "$(gsa_email "$GSA")" roles/artifactregistry.reader
        grant_role "$(gsa_email "$GSA")" roles/iam.securityReviewer
        ;;
    esac

    gcloud iam service-accounts add-iam-policy-binding "$(gsa_email "$GSA")" \
      --role="roles/iam.workloadIdentityUser" \
      --member="serviceAccount:${PROJECT_ID}.svc.id.goog[${NAMESPACE}/${KSA}]" >/dev/null

    kubectl annotate sa "$KSA" -n "$NAMESPACE" \
      iam.gke.io/gcp-service-account="$(gsa_email "$GSA")" --overwrite
    log "WI bound: ${NAMESPACE}/${KSA} → $(gsa_email "$GSA")"
  done
  log "✅ Workload Identity setup complete (read-only baseline)."
}

elevate_concierge() {
  grant_role "$(gsa_email cluster-maintenance-concierge)" roles/container.admin
  warn "⚠️ Concierge can now EXECUTE upgrades (container.admin)."
}
revoke_concierge() {
  revoke_role "$(gsa_email cluster-maintenance-concierge)" roles/container.admin
  log "✅ Concierge elevation revoked."
}

grant_logging_viewer(){ [[ $# -eq 1 ]] || die "usage: --grant-logging-viewer <agent>"; grant_role "$(gsa_email "$1")" roles/logging.viewer; }
revoke_logging_viewer(){ [[ $# -eq 1 ]] || die "usage: --revoke-logging-viewer <agent>"; revoke_role "$(gsa_email "$1")" roles/logging.viewer; }
grant_artifact_writer(){ grant_role "$(gsa_email security-sentinel)" roles/artifactregistry.writer; }
revoke_artifact_writer(){ revoke_role "$(gsa_email security-sentinel)" roles/artifactregistry.writer; }

docker_build() {
  need docker; need gcloud
  local REG_PATH="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}"
  gcloud auth configure-docker "${REGION}-docker.pkg.dev" -q
  for svc in "${SERVICES[@]}"; do
    log "Building $svc…"
    docker build -t "${REG_PATH}/${svc}:${GIT_SHA}" "services/${svc}"
    docker push "${REG_PATH}/${svc}:${GIT_SHA}"
  done
  log "✅ Docker images pushed. tag=${GIT_SHA}"
}

scan_fix_kubesystem() {
  need helm
  local chart="deploy/helm/sre-copilot"
  local -a HELM_VALUE_FILES=(-f deploy/envs/dev/values.yaml -f deploy/envs/dev/autopilot.yaml)
  if [[ "$LOW_FOOTPRINT" == "true" && -f "$VALUES_LOW_FP_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$VALUES_LOW_FP_FILE")
    log "[low-footprint] Including values: $VALUES_LOW_FP_FILE"
  fi
  if [[ "$FEATURES_OFF" == "true" && -f "$FEATURES_OFF_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$FEATURES_OFF_FILE")
    log "[features-off] Including values: $FEATURES_OFF_FILE"
  fi
  if [[ "$TUNING_OVERLAY" == "true" && -f "$TUNING_OVERLAY_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$TUNING_OVERLAY_FILE")
    log "[tuning] Including values: $TUNING_OVERLAY_FILE"
  fi

  local tmp_yaml; tmp_yaml="$(mktemp)"
  local tmp_dbg;  tmp_dbg="$(mktemp)"

  log "Rendering manifests with --debug to find sources…"
  if ! helm template "$chart" "${HELM_VALUE_FILES[@]}" --set features.admissionPolicy.enabled=false --debug > "$tmp_dbg" 2>/dev/null; then
    rm -f "$tmp_yaml" "$tmp_dbg"
    die "Helm render failed; fix template errors first."
  fi

  # Extract only the YAML (strip helm debug logs) and keep the '# Source:' markers
  awk '
    BEGIN{p=0}
    /^---/{p=1}
    p==1{print}
  ' "$tmp_dbg" > "$tmp_yaml"

  # Walk blocks separated by --- and find kube-system
  local IFS=
  local block src has_kube=false
  local found=0
  local -a offenders_sources=()
  while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" == '---'* ]]; then
      # finalize previous block
      if [[ "$has_kube" == "true" && -n "$src" ]]; then
        offenders_sources+=("$src")
        found=$((found+1))
      fi
      # reset for new block
      block=""
      src=""
      has_kube=false
    fi
    block+="$line"$'\n'
    # capture source marker
    if [[ "$line" =~ ^\#\ Source:\ (.+)$ ]]; then
      src="${BASH_REMATCH[1]}"
    fi
    # match exact metadata namespace lines only
    if [[ "$line" =~ ^[[:space:]]*namespace:[[:space:]]*kube-system[[:space:]]*$ ]]; then
      has_kube=true
    fi
  done < "$tmp_yaml"
  # finalize last block
  if [[ "$has_kube" == "true" && -n "$src" ]]; then
    offenders_sources+=("$src")
    found=$((found+1))
  fi

  if [[ "$found" -eq 0 ]]; then
    log "✅ No 'namespace: kube-system' in rendered manifests."
    rm -f "$tmp_yaml" "$tmp_dbg"
    return 0
  fi

  warn "Found $found rendered manifest(s) with 'namespace: kube-system'."
  echo "Source templates:"
  # de-dupe
  declare -A seen
  local -a uniq=()
  for s in "${offenders_sources[@]}"; do
    if [[ -z "${seen[$s]:-}" ]]; then uniq+=("$s"); seen[$s]=1; fi
  done
  for s in "${uniq[@]}"; do echo " - $s"; done
  echo

  # Propose fixes
  local did_local_fix=false
  local need_post_renderer=false
  for s in "${uniq[@]}"; do
    if [[ "$s" == charts/* ]]; then
      # vendored subchart: we avoid patching vendor files; suggest post-renderer
      need_post_renderer=true
      continue
    fi
    if [[ -f "$s" ]]; then
      echo "----- $s (preview) -----"
      grep -n -C3 -E 'namespace:[[:space:]]*kube-system' "$s" || true
      echo
      read -r -p "Replace kube-system with '{{ .Release.Namespace }}' in this file? [y/N] " ans
      case "$ans" in
        y|Y)
          cp "$s" "$s.bak"
          perl -0777 -pi -e 's/(\n[ \t]*namespace:\s*)kube-system\b/${1}{{ .Release.Namespace }}/g' "$s"
          # RoleBinding subjects, just in case
          perl -0777 -pi -e 's/(subjects:\s*(?:-.*\n)*?\s+namespace:\s*)kube-system\b/${1}{{ .Release.Namespace }}/g' "$s"
          echo "✔ Fixed $s (backup at $s.bak)"
          did_local_fix=true
          ;;
        *) echo "Skipped $s";;
      esac
      echo
    else
      need_post_renderer=true
    fi
  done

  if [[ "$need_post_renderer" == "true" ]]; then
    warn "Some offenders are inside vendored subcharts under charts/. We’ll enable a Helm post-renderer to rewrite 'namespace: kube-system' at install time."
    export AUTO_HELM_POST_RENDER_FIX="true"
    log "AUTO_HELM_POST_RENDER_FIX=true will be honored by helm_upgrade()."
  fi

  # Re-render quick check
  if [[ "$did_local_fix" == "true" ]]; then
    log "Re-rendering to verify local fixes…"
    helm template "$chart" "${HELM_VALUE_FILES[@]}" --set features.admissionPolicy.enabled=false > "$tmp_yaml"
    if grep -q -E '^[[:space:]]*namespace:[[:space:]]*kube-system[[:space:]]*$' "$tmp_yaml"; then
      warn "There are still kube-system lines (likely from subcharts). Post-renderer will handle them at deploy."
    else
      log "✅ Local sources no longer hardcode kube-system."
    fi
  fi

  rm -f "$tmp_yaml" "$tmp_dbg"
}

_write_post_renderer() {
  # Writes a tiny post-renderer that rewrites ONLY:
  #   metadata.namespace: kube-system
  #   subjects[].namespace: kube-system   (RoleBindings)
  # …to the release namespace.
  local pr="${1:-/tmp/helm_pr_ns.py}"
  cat > "$pr" << 'PY'
#!/usr/bin/env python3
import sys, re, os
doc = sys.stdin.read()

# Determine target namespace
ns = os.environ.get('RELEASE_NAMESPACE', '').strip() or os.environ.get('NAMESPACE','agent-system').strip()

# Split YAML stream but keep separators
parts = doc.split('\n---')
out = []
for p in parts:
    # Replace exact metadata.namespace lines (not selectors)
    p = re.sub(r'^([ \t]*namespace:\s*)kube-system\s*$', r'\1'+ns, p, flags=re.M)
    # Replace RoleBinding subjects[].namespace
    p = re.sub(r'(\n[ \t]*subjects:\s*(?:-.*\n)*?[ \t]*namespace:\s*)kube-system\b', r'\1'+ns, p, flags=re.M)
    out.append(p)
sys.stdout.write('\n---'.join(out))
PY
  chmod +x "$pr"
  echo "$pr"
}

preflight_autopilot_guard() {
  # Block accidental resources in kube-system
  if grep -R "namespace:\s*kube-system" deploy/helm/ >/dev/null 2>&1 ; then
    die "Templates reference kube-system. Autopilot forbids user resources there. Fix templates to use {{ .Release.Namespace }}."
  fi
}

helm_reset() {
  need helm; need kubectl
  log "Uninstalling previous sre-copilot release (if any)…"
  helm uninstall sre-copilot -n "$NAMESPACE" || true

  log "Deleting leftovers…"
  kubectl delete role,rolebinding,deploy,svc -n "$NAMESPACE" \
    -l app.kubernetes.io/part-of=sre-copilot --ignore-not-found || true
  kubectl delete validatingadmissionpolicybindings.admissionregistration.k8s.io \
    copilot-approval-required-binding --ignore-not-found || true
}

helm_reset() {
  need helm; need kubectl
  log "Uninstalling previous sre-copilot release (if any)…"
  helm uninstall sre-copilot -n "$NAMESPACE" || true

  log "Deleting leftover resources labeled as part of sre-copilot…"
  kubectl delete role,rolebinding,deploy,svc -n "$NAMESPACE" \
    -l app.kubernetes.io/part-of=sre-copilot --ignore-not-found || true

  # If you created a ValidatingAdmissionPolicyBinding earlier, remove it
  kubectl delete validatingadmissionpolicybindings.admissionregistration.k8s.io \
    copilot-approval-required-binding --ignore-not-found || true
}

helm_clean() {
  need helm
  pushd deploy/helm/sre-copilot >/dev/null
  rm -f Chart.lock
  rm -rf charts/*
  helm dependency build
  popd >/dev/null
  log "✅ Helm deps cleaned."
}

helm_upgrade() {
  need helm; need kubectl
  local rel="sre-copilot"
  local ns="$NAMESPACE"
  local REG_PATH="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}"
  local -a HELM_VALUE_FILES=(-f deploy/envs/dev/values.yaml -f deploy/envs/dev/autopilot.yaml)
  if [[ "$LOW_FOOTPRINT" == "true" && -f "$VALUES_LOW_FP_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$VALUES_LOW_FP_FILE")
    log "[low-footprint] Including values: $VALUES_LOW_FP_FILE"
  fi
  if [[ "$FEATURES_OFF" == "true" && -f "$FEATURES_OFF_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$FEATURES_OFF_FILE")
    log "[features-off] Including values: $FEATURES_OFF_FILE"
  fi
  if [[ "$TUNING_OVERLAY" == "true" && -f "$TUNING_OVERLAY_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$TUNING_OVERLAY_FILE")
    log "[tuning] Including values: $TUNING_OVERLAY_FILE"
  fi


  # Autopilot-safe: turn off kube-system exporters in kube-prometheus-stack
  local -a KPS_DISABLE_FLAGS=(
    --set kube-prometheus-stack.kubeEtcd.enabled=false
    --set kube-prometheus-stack.kubeScheduler.enabled=false
    --set kube-prometheus-stack.kubeControllerManager.enabled=false
    --set kube-prometheus-stack.coreDns.enabled=false
    --set kube-prometheus-stack.kubeProxy.enabled=false
  )

  # Unless explicitly enabled by env, we HARD-DISABLE all admission policy emitters
  local VAP_ON="${ENABLE_ADMISSION_POLICY:-false}"

  # Common sets used everywhere so subcharts don’t leak VAP
  local -a VAP_DISABLE_FLAGS=(
    --set features.admissionPolicy.enabled=false
    --set control-plane.features.admissionPolicy.enabled=false
    --set control-plane.approvalGuard.enabled=false
  )

  # If user truly wants VAP and cluster supports it, they can export ENABLE_ADMISSION_POLICY=true.
  # (We still purposely leave KPS exporters off for Autopilot.)
  if [[ "$VAP_ON" == "true" ]]; then
    # flip the flags only if explicitly asked
    VAP_DISABLE_FLAGS=(
      --set features.admissionPolicy.enabled=true
      --set control-plane.features.admissionPolicy.enabled=true
      --set control-plane.approvalGuard.enabled=true
    )
  fi

  log "[+] Linting chart…"
  helm lint deploy/helm/sre-copilot "${HELM_VALUE_FILES[@]}"

  # Preflight: when VAP is OFF, assert no VAP would render. Abort if it does.
  if [[ "$VAP_ON" != "true" ]]; then
    if ! preflight_assert_no_vap; then
      die "Refusing to deploy because a ValidatingAdmissionPolicy would be created but the feature is disabled."
    fi
  fi

  # Ensure namespace exists
  kubectl get ns "$ns" >/dev/null 2>&1 || kubectl create namespace "$ns"

  # If release exists but not DEPLOYED, purge helm records so we start clean
  local status
  status="$(helm status "$rel" -n "$ns" -o json 2>/dev/null || true)"
  if [[ -n "$status" ]] && ! helm history "$rel" -n "$ns" | grep -q "DEPLOYED"; then
    warn "[!] Release exists but is not DEPLOYED — resetting."
    helm uninstall "$rel" -n "$ns" || true
    kubectl -n "$ns" delete secret -l "owner=helm,name=${rel}" --ignore-not-found
  fi

  # Always remove VAP bits before install/upgrade (in case the flag flipped)
  purge_admission_policy || true

  log "[+] Helm upgrade/install → ${REG_PATH}:${GIT_SHA}"
  set +e
  helm upgrade --install "$rel" deploy/helm/sre-copilot \
    --namespace "$ns" --create-namespace \
    "${HELM_VALUE_FILES[@]}" \
    "${KPS_DISABLE_FLAGS[@]}" \
    "${VAP_DISABLE_FLAGS[@]}" \
    --set global.image.registry="${REG_PATH}" \
    --set global.image.tag="${GIT_SHA}" \
    --wait --timeout=5m
  local rc=$?
  set -e

  if [[ $rc -ne 0 ]]; then
    warn "Helm apply failed (rc=$rc). Purging likely orphans and retrying once…"
    purge_orphans_all "$ns"
    purge_admission_policy
    helm upgrade --install "$rel" deploy/helm/sre-copilot \
      --namespace "$ns" --create-namespace \
      "${HELM_VALUE_FILES[@]}" \
      "${KPS_DISABLE_FLAGS[@]}" \
      "${VAP_DISABLE_FLAGS[@]}" \
      --set global.image.registry="${REG_PATH}" \
      --set global.image.tag="${GIT_SHA}" \
      --wait --timeout=5m
    log "✅ Upgrade/install succeeded on retry."
  else
    log "✅ Upgrade/install complete."
  fi
}

auto_guard_vap_templates() {
  log "Scanning for ValidatingAdmissionPolicy templates…"
  local -a srcs=()
  while IFS= read -r -d '' f; do
    srcs+=("$f")
  done < <(grep -rlZ --include='*.yaml' --include='*.yml' -e 'kind:[[:space:]]*ValidatingAdmissionPolicy' deploy/helm || true)

  if [[ ${#srcs[@]} -eq 0 ]]; then
    log "No ValidatingAdmissionPolicy templates detected. Nothing to guard."
    return 0
  fi

  for f in "${srcs[@]}"; do
    if ! grep -q '{{- if .Values.features.validatingAdmissionPolicy.enabled -}}' "$f"; then
      log "Guarding $f"
      tmp="$(mktemp)"
      {
        echo '{{- if (default false .Values.features.validatingAdmissionPolicy.enabled) -}}'
        cat "$f"
        echo '{{- end -}}'
      } > "$tmp"
      mv "$tmp" "$f"
    else
      log "Already guarded: $f"
    fi
  done
  log "✅ Guarding complete."
}


purge_admission_policy() {
  kubectl delete validatingadmissionpolicy copilot-approval-required --ignore-not-found
  kubectl delete validatingadmissionpolicybinding copilot-approval-required-binding --ignore-not-found
}

# Preflight: ensure no VAP is rendered (unless explicitly enabled)
preflight_assert_no_vap() {
  local -a HELM_VALUE_FILES=(-f deploy/envs/dev/values.yaml -f deploy/envs/dev/autopilot.yaml)
  if [[ "$LOW_FOOTPRINT" == "true" && -f "$VALUES_LOW_FP_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$VALUES_LOW_FP_FILE")
    log "[low-footprint] Including values: $VALUES_LOW_FP_FILE"
  fi
  if [[ "$FEATURES_OFF" == "true" && -f "$FEATURES_OFF_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$FEATURES_OFF_FILE")
    log "[features-off] Including values: $FEATURES_OFF_FILE"
  fi
  if [[ "$TUNING_OVERLAY" == "true" && -f "$TUNING_OVERLAY_FILE" ]]; then
    HELM_VALUE_FILES+=(-f "$TUNING_OVERLAY_FILE")
    log "[tuning] Including values: $TUNING_OVERLAY_FILE"
  fi

  local tmp_dbg; tmp_dbg="$(mktemp)"
  # Render with debug so we can map back to source files
  helm template deploy/helm/sre-copilot \
    "${HELM_VALUE_FILES[@]}" \
    --debug \
    --set features.admissionPolicy.enabled=false \
    --set control-plane.features.admissionPolicy.enabled=false \
    --set control-plane.approvalGuard.enabled=false \
    > "$tmp_dbg" 2>/dev/null || true

  # Extract YAML blocks (keep "# Source: ..." markers)
  local tmp_yaml; tmp_yaml="$(mktemp)"
  awk 'BEGIN{p=0} /^---/{p=1} p==1{print}' "$tmp_dbg" > "$tmp_yaml"

  if ! grep -q '^kind:[[:space:]]*ValidatingAdmissionPolicy[[:space:]]*$' "$tmp_yaml"; then
    rm -f "$tmp_yaml" "$tmp_dbg"
    return 0
  fi

  echo
  echo "[✖] A ValidatingAdmissionPolicy would still be rendered even with the feature disabled."
  echo "    Offending template source(s):"
  # Print the Source: headers for any block that contains the VAP kind.
  awk -v RS='---' '
    /(^|\n)kind:[ \t]*ValidatingAdmissionPolicy([ \t]*|$)/ {
      src="(unknown)"; if (match($0, /^# Source:[ \t]*(.*)$/, m)) { src=m[1]; }
      print " - " src;
    }' "$tmp_yaml" | sort -u

  echo
  echo "Fix: wrap the ENTIRE document in a guard, e.g.:"
  echo "{{- if and (default true (index .Values \"control-plane\" \"approvalGuard\" \"enabled\")) (default false (index .Values \"features\" \"admissionPolicy\" \"enabled\")) }}"
  echo "…resource yaml…"
  echo "{{- end }}"
  rm -f "$tmp_yaml" "$tmp_dbg"
  return 1
}

purge_orphans_all() {
  local ns="$1"
  kubectl -n "$ns" delete deploy,svc,role,rolebinding,sa,sts \
    -l app.kubernetes.io/part-of=sre-copilot --ignore-not-found || true

  # explicit names as a safety net
  kubectl -n "$ns" delete sa sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete role sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete rolebinding sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete svc sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete deploy sre-copilot-perf-capacity-optimizer --ignore-not-found
}

preclean_orphans() {
  local ns="$1"
  # Delete known names we use; extend this list if you add components
  kubectl -n "$ns" delete deploy sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete svc sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete role sre-copilot-perf-capacity-optimizer --ignore-not-found
  kubectl -n "$ns" delete rolebinding sre-copilot-perf-capacity-optimizer --ignore-not-found
  # Defensive: clean kube-system leftovers
  kubectl -n kube-system delete svc sre-copilot* --ignore-not-found
}

supports_vap() {
  kubectl api-resources --no-headers 2>/dev/null | \
    grep -q '^validatingadmissionpolicies\.admissionregistration\.k8s\.io'
}

validate() {
  log "Kube context & API:"
  kubectl config current-context || true
  # Avoid --short (not supported on some kubectl builds)
  kubectl version --client=true || true
  # Server version (don’t fail if permissions are restricted)
  kubectl version || true

  log "Helm release state:"
  helm list -n "$NAMESPACE" || true
  local hs; hs="$(helm status sre-copilot -n "$NAMESPACE" 2>/dev/null || true)"
  if [[ -n "$hs" ]]; then echo "$hs" | sed -n '1,50p'; fi

  log "Preflight: templates accidentally targeting kube-system?"
  grep -R --line-number -E 'namespace:[[:space:]]*kube-system' deploy/helm/ || true

  log "Agent pods (overview):"
  kubectl get pods -n "$NAMESPACE" -o wide || true

  log "Non-Running pods (phase!=Running):"
  kubectl get pods -n "$NAMESPACE" --no-headers 2>/dev/null | awk '$3!="Running"{print $1,$3,$4,$5}' || true
}

deploy_boutique() {
  log "Deploying Online Boutique…"
  kubectl create namespace boutique --dry-run=client -o yaml | kubectl apply -f -
  kubectl apply -n boutique -f https://raw.githubusercontent.com/GoogleCloudPlatform/microservices-demo/main/release/kubernetes-manifests.yaml
  kubectl wait --for=condition=Available deployment --all -n boutique --timeout=5m
  kubectl get svc frontend -n boutique
  log "✅ Boutique deployed. Will try EXTERNAL-IP first when generating traffic."
}

# PID files for background tasks
PF_PID_FILE="/tmp/sre_cp_boutique_pf.pid"
CURL_PID_FILE="/tmp/sre_cp_boutique_curl.pid"

generate_traffic() {
  need kubectl; need curl
  log "Starting traffic generator (QPS=${TG_RATE_QPS}, DURATION_SEC=${TG_DURATION_SEC:-0})…"
  local ip=""
  ip="$(kubectl get svc/frontend -n boutique -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || true)"
  if [[ -z "${ip}" ]]; then
    warn "No EXTERNAL-IP yet; starting port-forward on :${TG_PF_LOCALPORT}"
    # stop existing pf if any
    stop_traffic_pf_only || true
    kubectl port-forward -n boutique svc/frontend "${TG_PF_LOCALPORT}:80" >/dev/null 2>&1 &
    echo $! > "${PF_PID_FILE}"
    sleep 2
    ip="127.0.0.1:${TG_PF_LOCALPORT}"
  fi

  # stop existing curl loop if any
  stop_traffic_curl_only || true

  if [[ "${TG_DURATION_SEC}" -gt 0 ]]; then
    # fixed duration
    ( for ((i=0; i<${TG_DURATION_SEC}*${TG_RATE_QPS}; i++)); do
        curl -m 3 -s "http://${ip}/" >/dev/null || true
        sleep "$(awk "BEGIN {print 1/${TG_RATE_QPS}}")"
      done
    ) &
  else
    # run until stopped
    ( while true; do
        curl -m 3 -s "http://${ip}/" >/dev/null || true
        sleep "$(awk "BEGIN {print 1/${TG_RATE_QPS}}")"
      done
    ) &
  fi
  echo $! > "${CURL_PID_FILE}"
  log "✅ Traffic running against http://${ip}/  (pid=$(cat "${CURL_PID_FILE}"))"
  log "Use --stop-traffic to stop."
}

stop_traffic_curl_only() {
  if [[ -f "${CURL_PID_FILE}" ]]; then
    local pid; pid="$(cat "${CURL_PID_FILE}" || true)"
    if [[ -n "${pid}" ]] && ps -p "${pid}" >/dev/null 2>&1; then
      kill "${pid}" || true
    fi
    rm -f "${CURL_PID_FILE}"
    log "Stopped curl traffic loop."
  fi
}

purge_helm_release() {
  local rel="$1" ns="$2"
  # Best-effort uninstall, then purge Helm v3 secrets
  helm uninstall "$rel" -n "$ns" >/dev/null 2>&1 || true
  kubectl -n "$ns" delete secret -l "owner=helm,name=${rel}" --ignore-not-found
}

stop_traffic_pf_only() {
  if [[ -f "${PF_PID_FILE}" ]]; then
    local pid; pid="$(cat "${PF_PID_FILE}" || true)"
    if [[ -n "${pid}" ]] && ps -p "${pid}" >/dev/null 2>&1; then
      kill "${pid}" || true
    fi
    rm -f "${PF_PID_FILE}"
    log "Stopped port-forward."
  fi
}

stop_traffic() {
  stop_traffic_curl_only || true
  stop_traffic_pf_only || true
  log "✅ Traffic generator fully stopped."
}

usage() {
cat <<'EOF'
Usage: scripts/manage_sre_copilot.sh [options]

Core:
  --setup-wi            Create GSAs/KSAs and bind Workload Identity (read-only)
  --docker-build        Build & push Docker images for services/*
  --helm-clean          Clean Helm (Chart.lock, charts/*, helm dependency build)
  --helm-upgrade        Helm upgrade/install umbrella chart
  --validate            Show nodes/pods + WI annotations
  --scan-fix-kubesystem Render with sources; interactively fix local templates; auto-enable post-renderer for vendor charts
  --auto-guard-vap      Auto-detect any ValidatingAdmissionPolicy templates and wrap the entire file in a guard
Roles:
  --elevate-concierge           Grant roles/container.admin to Concierge GSA
  --revoke-concierge-elevation  Revoke container.admin from Concierge GSA
  --grant-logging-viewer AGENT  Grant roles/logging.viewer to <agent> GSA
  --revoke-logging-viewer AGENT Revoke roles/logging.viewer from <agent> GSA
  --grant-artifact-writer       Grant roles/artifactregistry.writer to Security Sentinel
  --revoke-artifact-writer      Revoke roles/artifactregistry.writer from Security Sentinel

Demo app:
  --deploy-boutique     Deploy Online Boutique (namespace: boutique)

Traffic:
  --generate-traffic    Start a background HTTP load to Boutique frontend.
                        Uses EXTERNAL-IP if available, else port-forwards to :$TG_PF_LOCALPORT.
                        Env overrides: TG_RATE_QPS (default 2), TG_DURATION_SEC (0 = infinite)
  --stop-traffic        Stop background traffic and port-forward

Profile:
  --low-footprint        Include $VALUES_LOW_FP_FILE to minimize CPU/mem, disable heavy extras
  --features-off         Include $FEATURES_OFF_FILE to default VAP and similar features to off
  --tuning-overlay       Include $TUNING_OVERLAY_FILE (replicas/resources/disk tuning)
Upgrade flags:
  --force-upgrade        Use 'helm upgrade --force' to recreate immutable-field resources

Examples:
  scripts/manage_sre_copilot.sh --setup-wi --docker-build --helm-clean --helm-upgrade --validate --deploy-boutique
  TG_RATE_QPS=5 scripts/manage_sre_copilot.sh --generate-traffic
  scripts/manage_sre_copilot.sh --stop-traffic
EOF
}

# --- Helpers for JSON processing (jq recommended but optional) ---
need_jq(){ command -v jq >/dev/null 2>&1 || warn "jq not found; some structured checks will be best-effort."; }

first_nonrunning_pod() {
  kubectl get pods -n "$NAMESPACE" -o json \
  | jq -r '.items[] | select(.status.phase!="Running") | .metadata.name' 2>/dev/null | head -n1
}

check_requests_set() {
  # Returns pods missing requests
  kubectl get pods -n "$NAMESPACE" -o json \
  | jq -r '.items[]
      | select(.status.phase!="Succeeded")
      | select(any(.spec.containers[]?; (.resources.requests|type)!="object"))
      | .metadata.name' 2>/dev/null
}

check_disallowed_security() {
  # privileged, hostNetwork/PID/IPC, hostPath volumes
  kubectl get pods -n "$NAMESPACE" -o json \
  | jq -r '.items[]
      | select(.status.phase!="Succeeded")
      | select(any(.spec.containers[]?; .securityContext.privileged==true)
              or .spec.hostNetwork==true
              or .spec.hostPID==true
              or .spec.hostIPC==true
              or any(.spec.volumes[]?; has("hostPath")))
      | .metadata.name' 2>/dev/null
}

check_nodeport_services() {
  kubectl get svc -n "$NAMESPACE" -o json \
  | jq -r '.items[] | select(.spec.type=="NodePort") | .metadata.name' 2>/dev/null
}

helm_deployed_state() {
  # prints DEPLOYED / PENDING / FAILED / empty
  local rel="${1:-sre-copilot}" ns="${2:-$NAMESPACE}"
  helm history "$rel" -n "$ns" 2>/dev/null | awk 'NR>1 {print $5}' | tail -n1
}

describe_first_failing() {
  local p; p="$(first_nonrunning_pod)"
  if [[ -n "$p" ]]; then
    log "Describe for first failing pod: $p"
    kubectl describe pod "$p" -n "$NAMESPACE" | sed -n '1,200p'
  fi
}

wi_check_annotations() {
  log "KSA → GSA annotations (Workload Identity):"
  kubectl get sa -n "$NAMESPACE" -o jsonpath='{range .items[*]}{.metadata.name}{" => "}{.metadata.annotations.iam\.gke\.io/gcp-service-account}{"\n"}{end}' || true
}

preflight_templates_for_kubesystem() {
  if grep -R --line-number -E '^[[:space:]]*namespace:[[:space:]]*kube-system' deploy/helm/ >/dev/null 2>&1; then
    warn "Templates contain 'namespace: kube-system' — Autopilot forbids user resources there."
    grep -R --line-number -E '^[[:space:]]*namespace:[[:space:]]*kube-system' deploy/helm/ || true
  fi
}

boutique_status() {
  if kubectl get ns boutique >/dev/null 2>&1; then
    log "Online Boutique status:"
    kubectl get deploy -n boutique
    kubectl get svc frontend -n boutique -o wide || true
  else
    note "Online Boutique not installed (namespace 'boutique' not found)."
  fi
}

traffic_status() {
  local PF_PID_FILE="/tmp/sre_cp_boutique_pf.pid"
  local CURL_PID_FILE="/tmp/sre_cp_boutique_curl.pid"
  [[ -f "$PF_PID_FILE" ]] && note "port-forward PID: $(cat "$PF_PID_FILE")" || note "port-forward: not running"
  [[ -f "$CURL_PID_FILE" ]] && note "traffic PID: $(cat "$CURL_PID_FILE")" || note "traffic: not running"
}

### MAIN
if [[ $# -eq 0 ]]; then usage; exit 1; fi
need gcloud; need kubectl
gcloud container clusters get-credentials "$CLUSTER_NAME" --region "$REGION" --project "$PROJECT_ID" >/dev/null

while [[ $# -gt 0 ]]; do
  case "$1" in
    --setup-wi) setup_wi ;;
    --docker-build) docker_build ;;
    --helm-reset) helm_reset ;;
    --helm-clean) helm_clean ;;
    --helm-upgrade) helm_upgrade ;;
    --validate) validate ;;
    --deploy-boutique) deploy_boutique ;;
    --generate-traffic) generate_traffic ;;
    --stop-traffic) stop_traffic ;;
    --elevate-concierge) elevate_concierge ;;
    --revoke-concierge-elevation) revoke_concierge ;;
    --grant-logging-viewer) shift; grant_logging_viewer "${1:-}";;
    --revoke-logging-viewer) shift; revoke_logging_viewer "${1:-}";;
    --grant-artifact-writer) grant_artifact_writer ;;
    --revoke-artifact-writer) revoke_artifact_writer ;;
    --scan-fix-kubesystem) scan_fix_kubesystem ;;
    --auto-guard-vap) auto_guard_vap_templates ;;
    --low-footprint) LOW_FOOTPRINT=true ;;
    --features-off) FEATURES_OFF=true ;;
    --tuning-overlay) TUNING_OVERLAY=true ;;
    --force-upgrade) HELM_FORCE=true ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift || true
done
