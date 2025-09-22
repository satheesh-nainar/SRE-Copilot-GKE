
package schema

import (
	"crypto/sha256"
	"encoding/json"
	"sort"
	"time"

	"github.com/google/uuid"
	"github.com/srecopilot/api-change-guardian/internal/models"
)

// Compare performs a simplified drift detection: it compares keys/types found in live responses
// against the OpenAPI/JSON Schema. It flags new required fields, dropped fields, and type changes.
func Compare(spec models.OpenAPISchema, samples []models.TrafficSample) []models.Finding {
	findings := []models.Finding{}
	index := map[string]models.PathItem(spec.Paths)

	for path, item := range index {
		ops := []struct{ method string; op *models.Operation }{
			{"GET", item.Get}, {"POST", item.Post}, {"PUT", item.Put}, {"PATCH", item.Patch}, {"DELETE", item.Delete},
		}
		for _, m := range ops {
			if m.op == nil { continue }
			// gather samples for this path+method
			var rel []models.TrafficSample
			for _, s := range samples {
				if s.Path == path && s.Method == m.method { rel = append(rel, s) }
			}
			if len(rel) == 0 { continue }

			// Build observed key set from responses
			obsKeys := map[string]string{}
			for _, s := range rel {
				for k, v := range s.Response {
					obsKeys[k] = typeOf(v)
				}
			}
			// Extract expected keys/types if present in response schema (simplified)
			expected := map[string]string{}
			if rsp, ok := m.op.Responses["200"]; ok {
				b, _ := json.Marshal(rsp.Schema)
				var m map[string]any
				_ = json.Unmarshal(b, &m)
				if props, ok := m["properties"].(map[string]any); ok {
					for k, vv := range props {
						if mm, ok := vv.(map[string]any); ok {
							expected[k] = str(mm["type"])
						}
					}
				}
			}

			missing := diffKeys(expected, obsKeys) // expected but not observed => potential drop
			added := diffKeys(obsKeys, expected)   // observed but not in spec => new/unknown
			changed := []string{}
			for k, t := range expected {
				if obs, ok := obsKeys[k]; ok && obs != t { changed = append(changed, k) }
			}
			sort.Strings(missing); sort.Strings(added); sort.Strings(changed)

			risk := models.RiskNonBreaking
			if len(missing) > 0 || len(changed) > 0 { risk = models.RiskBreakingMajor }
			if len(added) > 0 && risk != models.RiskBreakingMajor { risk = models.RiskSoftWarning }

			if risk != "" && (len(missing)+len(added)+len(changed)) > 0 {
				e := map[string]any{
					"missing_keys": missing,
					"added_keys": added,
					"type_changes": changed,
				}
				findings = append(findings, models.Finding{
					ID: uuid.NewString(),
					Service: spec.Info.Title,
					Endpoint: m.method + " " + path,
					Risk: risk,
					Evidence: e,
					SuggestedFix: "Consider introducing /v2 with defaulting for new fields; keep /v1 for N weeks.",
					CreatedAt: time.Now(),
				})
			}
		}
	}
	return findings
}

func diffKeys(a, b map[string]string) []string {
	out := []string{}
	for k := range a { if _, ok := b[k]; !ok { out = append(out, k) } }
	return out
}

func str(v any) string {
	if s, ok := v.(string); ok { return s }
	return ""
}

func typeOf(v any) string {
	switch v.(type) {
	case string: return "string"
	case float64, float32, int, int64: return "number"
	case bool: return "boolean"
	case []any: return "array"
	case map[string]any: return "object"
	default:
		b, _ := json.Marshal(v)
		s := sha256.Sum256(b)
		return string(s[:])
	}
}
