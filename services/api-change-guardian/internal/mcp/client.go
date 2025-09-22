
package mcp

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"

	"go.uber.org/zap"

	"github.com/srecopilot/api-change-guardian/internal/models"
)

type Client struct {
	endpoints []string
	log *zap.Logger
	http *http.Client
}

func New(endpoints []string, log *zap.Logger) *Client {
	return &Client{ endpoints: endpoints, log: log, http: &http.Client{} }
}

// DiscoverSchemas pulls OpenAPI/JSON Schema documents from the configured endpoints.
// The result is keyed by service name (derived from the URL host or x-svc-name field).
func (c *Client) DiscoverSchemas(ctx context.Context) (map[string]models.OpenAPISchema, error) {
	out := map[string]models.OpenAPISchema{}
	for _, ep := range c.endpoints {
		req, _ := http.NewRequestWithContext(ctx, "GET", ep, nil)
		resp, err := c.http.Do(req)
		if err != nil { return nil, err }
		b, _ := io.ReadAll(resp.Body); resp.Body.Close()
		if resp.StatusCode != 200 {
			return nil, fmt.Errorf("schema fetch failed: %s => %s", ep, resp.Status)
		}
		var doc models.OpenAPISchema
		if err := json.Unmarshal(b, &doc); err != nil { return nil, err }
		name := doc.Info.Title
		if name == "" { name = ep }
		out[name] = doc
	}
	if len(out) == 0 {
		// produce a tiny example if nothing configured (dev mode)
		out["example"] = models.OpenAPISchema{ Info: models.Info{Title: "example"}, Paths: map[string]models.PathItem{"/api/v1/echo": { Post: &models.Operation{ OperationID: "echo", RequestBody: map[string]string{"type":"object"}, Responses: map[string]models.Response{"200": { Description: "ok", Schema: map[string]string{"type":"object"}}}}}}}
	}
	return out, nil
}
