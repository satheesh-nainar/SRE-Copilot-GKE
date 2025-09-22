#!/usr/bin/env bash
# Remove admission configs & kube-system objects from Helm output (works with plain awk).
awk -v RS="---" '
  function reject(doc) {
    # Drop any admissionregistration.* API objects (webhooks, policies, bindings)
    if (doc ~ /apiVersion:[[:space:]]*admissionregistration\.k8s\.io\//) { return 1 }
    if (doc ~ /kind:[[:space:]]*ValidatingWebhookConfiguration/)        { return 1 }
    if (doc ~ /kind:[[:space:]]*MutatingWebhookConfiguration/)          { return 1 }
    if (doc ~ /kind:[[:space:]]*ValidatingAdmissionPolicy\b/)           { return 1 }
    if (doc ~ /kind:[[:space:]]*ValidatingAdmissionPolicyBinding\b/)    { return 1 }
    # Drop anything aimed at kube-system
    if (doc ~ /(^|\n)[[:space:]]*namespace:[[:space:]]*kube-system([[:space:]]|$)/) { return 1 }
    return 0
  }
  { if (length($0) > 5 && !reject($0)) { print "---"; print $0 } }
' -
