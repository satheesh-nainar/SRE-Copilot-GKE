SVC=security-sentinel
IMG ?= ghcr.io/example/$(SVC):latest
NAMESPACE ?= agent-system

.PHONY: fmt lint test build push helm

fmt:
	@echo "Nothing to format (python black optional)."

lint:
	@echo "Lint hooks optional."

test:
	pytest -q

build:
	docker build -t $(IMG) .

push:
	docker push $(IMG)

helm:
	helm upgrade --install $(SVC) ../../deploy/helm/$(SVC) -n $(NAMESPACE) --create-namespace
