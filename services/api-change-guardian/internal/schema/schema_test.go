
package schema

import (
	"testing"

	"github.com/srecopilot/api-change-guardian/internal/models"
)

func TestCompareDetectsBreaking(t *testing.T) {
	spec := models.OpenAPISchema{
		Info: models.Info{Title: "frontend"},
		Paths: map[string]models.PathItem{
			"/api/v1/cart": { Get: &models.Operation{
				OperationID: "getCart",
				Responses: map[string]models.Response{
					"200": { Schema: map[string]any{
						"type":"object",
						"properties": map[string]any{ "items": map[string]any{"type":"array"}, "total": map[string]any{"type":"number"} },
					}},
				},
			}},
		},
	}
	samples := []models.TrafficSample{{
		Service: "frontend", Method:"GET", Path:"/api/v1/cart",
		Response: map[string]any{"items":[]any{}, "subtotal": 12.3},
	}}
	f := Compare(spec, samples)
	if len(f) == 0 { t.Fatalf("expected a finding") }
	if f[0].Risk != models.RiskBreakingMajor { t.Fatalf("expected BREAKING_MAJOR, got %s", f[0].Risk) }
}
