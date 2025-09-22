
# syntax=docker/dockerfile:1
ARG GO_VERSION=1.23
FROM golang:${GO_VERSION}-bookworm AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/api-change-guardian ./cmd/server

FROM gcr.io/distroless/base-debian12
WORKDIR /
COPY --from=build /out/api-change-guardian /api-change-guardian
EXPOSE 8080
USER 65532:65532
ENTRYPOINT ["/api-change-guardian"]
