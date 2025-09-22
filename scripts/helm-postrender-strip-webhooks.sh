#!/usr/bin/env bash
# Requires yq v4 in PATH.
yq eval 'select(.kind != "ValidatingWebhookConfiguration" and .kind != "MutatingWebhookConfiguration")' -
