
package ai

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"time"
)

var (
	cpURL     = getenv("CONTROL_PLANE_URL", "http://localhost:8000")
	httpc     = &http.Client{ Timeout: 10 * time.Second, Transport: &http.Transport{
		DialContext: (&net.Dialer{ Timeout: 5 * time.Second }).DialContext,
		MaxIdleConns: 100, IdleConnTimeout: 90 * time.Second,
	}}
	llmExplainPath = "/api/llm/explain-plan"
)

func getenv(k, def string) string {
	if v := os.Getenv(k); v != "" { return v }
	return def
}

type explainResponse struct {
	Explanation string `json:"explanation"`
}

func ExplainPlan(ctx context.Context, plan map[string]any) (string, error) {
	body := map[string]any{"payload": plan}
	b, _ := json.Marshal(body)
	req, err := http.NewRequestWithContext(ctx, "POST", tcpURL+llmExplainPath, bytes.NewReader(b))
	if err != nil { return "", err }
	req.Header.Set("Content-Type", "application/json")

	resp, err := httpc.Do(req)
	if err != nil { return "", err }
	defer resp.Body.Close()
	if resp.StatusCode >= 300 {
		slurp, _ := io.ReadAll(resp.Body)
		return "", fmt.Errorf("llm explain failed: %s", string(slurp))
	}
	var out explainResponse
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil { return "", err }
	return out.Explanation, nil
}
