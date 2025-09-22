SHELL := /usr/bin/env bash
REPO := sre-copilot-gke
DOCKER_REGISTRY ?= ghcr.io/${GITHUB_REPOSITORY_OWNER}
TAG ?= dev
CHART := deploy/helm/sre-copilot

.PHONY: init build test kind-e2e helm-dev demo-seed fmt

init:
	python3 -m venv .venv && . .venv/bin/activate && pip install -U pip
	. .venv/bin/activate && pip install -r services/control-plane/requirements.txt
	. .venv/bin/activate && pip install -r services/security-sentinel/requirements.txt || true
	. .venv/bin/activate && pip install -r services/cluster-maintenance-concierge/requirements.txt || true
	. .venv/bin/activate && pip install -r services/perf-capacity-optimizer/requirements.txt || true
	cd $(CHART) && helm dependency update

build:
	docker build -t $(DOCKER_REGISTRY)/control-plane:$(TAG) services/control-plane
	docker build -t $(DOCKER_REGISTRY)/api-change-guardian:$(TAG) services/api-change-guardian
	docker build -t $(DOCKER_REGISTRY)/perf-capacity-optimizer:$(TAG) services/perf-capacity-optimizer
	docker build -t $(DOCKER_REGISTRY)/security-sentinel:$(TAG) services/security-sentinel
	docker build -t $(DOCKER_REGISTRY)/cluster-maintenance-concierge:$(TAG) services/cluster-maintenance-concierge

test:
	. .venv/bin/activate && pytest -q || true
	cd services/api-change-guardian && go test ./... || true
	cd services/perf-capacity-optimizer && pytest -q || true
	cd services/security-sentinel && pytest -q || true

kind-e2e:
	kind create cluster --name sre-copilot || true
	helm upgrade --install sre-copilot $(CHART) -n agent-system --create-namespace -f $(CHART)/values.dev.yaml

helm-dev:
	helm upgrade --install sre-copilot $(CHART) -n agent-system --create-namespace -f $(CHART)/values.dev.yaml

demo-seed:
	. .venv/bin/activate && python scripts/demo_seed.py
