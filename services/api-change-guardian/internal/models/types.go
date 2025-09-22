
package models

import "time"

type Info struct {
	Title string `json:"title"`
}

type Response struct {
	Description string `json:"description"`
	Schema      any    `json:"schema"`
}

type Operation struct {
	OperationID string                 `json:"operationId"`
	RequestBody any                    `json:"requestBody"` // simplified
	Responses   map[string]Response    `json:"responses"`
}

type PathItem struct {
	Get    *Operation `json:"get,omitempty"`
	Post   *Operation `json:"post,omitempty"`
	Put    *Operation `json:"put,omitempty"`
	Patch  *Operation `json:"patch,omitempty"`
	Delete *Operation `json:"delete,omitempty"`
}

type OpenAPISchema struct {
	OpenAPI string              `json:"openapi"`
	Info    Info                `json:"info"`
	Paths   map[string]PathItem `json:"paths"`
}

type TrafficSample struct {
	Service   string         `json:"service"`
	Method    string         `json:"method"`
	Path      string         `json:"path"`
	Status    int            `json:"status"`
	LatencyMs int64          `json:"latency_ms"`
	Request   map[string]any `json:"request"`
	Response  map[string]any `json:"response"`
}

type Risk string
const (
	RiskBreakingMajor Risk = "BREAKING_MAJOR"
	RiskSoftWarning   Risk = "SOFT_WARNING"
	RiskNonBreaking   Risk = "NON_BREAKING"
)

type Finding struct {
	ID           string         `json:"id"`
	Service      string         `json:"service"`
	Endpoint     string         `json:"endpoint"`
	Risk         Risk           `json:"risk"`
	Evidence     map[string]any `json:"evidence"`
	SuggestedFix string         `json:"suggested_fix"`
	CreatedAt    time.Time      `json:"created_at"`
}

type ShadowRequest struct {
	URL     string            `json:"url"`
	Method  string            `json:"method"`
	Headers map[string]string `json:"headers"`
	Body    map[string]any    `json:"body"`
}

type ShadowResult struct {
	Status       int    `json:"status"`
	LatencyMs    int64  `json:"latency_ms"`
	BodyHash     string `json:"body_hash"`
	ResponseSize int    `json:"response_size"`
}
