
SHELL := /bin/bash
APP := api-change-guardian

.PHONY: build run test docker

build:
	GO111MODULE=on CGO_ENABLED=0 go build -o bin/$(APP) ./cmd/server

run:
	PORT=8080 go run ./cmd/server

test:
	go test ./... -v

docker:
	docker build -t $(APP):local .
