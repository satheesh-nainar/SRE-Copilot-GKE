
package shadow

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"net/http"
	"time"

	"github.com/srecopilot/api-change-guardian/internal/models"
)

func Run(ctx context.Context, req models.ShadowRequest) (models.ShadowResult, error) {
	client := &http.Client{ Timeout: 15 * time.Second }
	b, _ := json.Marshal(maskPII(req.Body))
	httpReq, _ := http.NewRequestWithContext(ctx, req.Method, req.URL, bytes.NewReader(b))
	for k, v := range req.Headers { httpReq.Header.Set(k, v) }
	httpReq.Header.Set("X-Shadow", "true")
	httpReq.Header.Set("Content-Type", "application/json")

	resp, err := client.Do(httpReq)
	if err != nil { return models.ShadowResult{}, err }
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	h := sha256.Sum256(body)
	return models.ShadowResult{
		Status: resp.StatusCode,
		LatencyMs: 0, // caller measures
		BodyHash: hex.EncodeToString(h[:]),
		ResponseSize: len(body),
	}, nil
}
