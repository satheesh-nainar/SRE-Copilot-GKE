
package config

import (
	"os"
	"strconv"
	"strings"
)

type Config struct {
	Port         int
	DBDsn        string
	McpEndpoints []string
	TrafficTap   string // "envoy" or "file:/path/to/access.jsonl"
}

func FromEnv() Config {
	port := 8080
	if v := os.Getenv("PORT"); v != "" {
		if p, err := strconv.Atoi(v); err == nil { port = p }
	}
	endpoints := []string{}
	if v := os.Getenv("MCP_ENDPOINTS"); v != "" {
		for _, s := range strings.Split(v, ",") {
			if x := strings.TrimSpace(s); x != "" { endpoints = append(endpoints, x) }
		}
	}
	return Config{
		Port:         port,
		DBDsn:        os.Getenv("DB_DSN"),
		McpEndpoints: endpoints,
		TrafficTap:   os.Getenv("TRAFFIC_TAP"),
	}
}
