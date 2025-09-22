
package httpapi

import (
	"encoding/json"
	"io"
	"net/http"
	"time"

	"github.com/go-chi/chi/v5"
	"go.uber.org/zap"

	"github.com/srecopilot/api-change-guardian/internal/config"
	"github.com/srecopilot/api-change-guardian/internal/metrics"
	"github.com/srecopilot/api-change-guardian/internal/mcp"
	"github.com/srecopilot/api-change-guardian/internal/models"
	"github.com/srecopilot/api-change-guardian/internal/plan"
	"github.com/srecopilot/api-change-guardian/internal/schema"
	"github.com/srecopilot/api-change-guardian/internal/shadow"
	"github.com/srecopilot/api-change-guardian/internal/store"
)

type Server struct {
	log   *zap.Logger
	store *store.Store
	mcp   *mcp.Client
	cfg   config.Config
}

func NewServer(cfg config.Config, log *zap.Logger) (http.Handler, func(), error) {
	st, err := store.New(cfg.DBDsn, log)
	if err != nil { return nil, func(){}, err }
	mc := mcp.New(cfg.McpEndpoints, log)

	s := &Server{log: log, store: st, mcp: mc, cfg: cfg}
	r := chi.NewRouter()

	r.Post("/watch/start", s.startWatch)
	r.Get("/findings", s.getFindings)
	r.Post("/plan/{service}", s.generatePlan)
	r.Post("/shadow/test", s.shadowTest)

	cleanup := func(){ st.Close() }
	return r, cleanup, nil
}

func (s *Server) startWatch(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()

	// Fetch schemas via MCP
	schemas, err := s.mcp.DiscoverSchemas(ctx)
	if err != nil { http.Error(w, err.Error(), 500); return }

	// (Optional) pull traffic samples; here we expect client to POST JSON samples for PoC
	var samples []models.TrafficSample
	if r.Body != nil {
		defer r.Body.Close()
		b, _ := io.ReadAll(r.Body)
		if len(b) > 0 {
			_ = json.Unmarshal(b, &samples)
		}
	}

	findings := []models.Finding{}
	for svc, sc := range schemas {
		obs := filterSamples(samples, svc)
		res := schema.Compare(sc, obs)
		for _, f := range res {
			_ = s.store.InsertFinding(ctx, f)
			findings = append(findings, f)
		}
	}

	metrics.SchemaDriftTotal.Add(float64(len(findings)))
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]any{"ok": true, "count": len(findings)})
}

func filterSamples(samples []models.TrafficSample, svc string) []models.TrafficSample {
	out := []models.TrafficSample{}
	for _, s := range samples { if s.Service == svc { out = append(out, s) } }
	return out
}

func (s *Server) getFindings(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()
	service := r.URL.Query().Get("service")
	risk := r.URL.Query().Get("risk")
	list, err := s.store.ListFindings(ctx, service, risk)
	if err != nil { http.Error(w, err.Error(), 500); return }
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(list)
}

func (s *Server) generatePlan(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()
	service := chi.URLParam(r, "service")
	if service == "" { http.Error(w, "missing service", 400); return }

	f, err := s.store.ListFindings(ctx, service, "")
	if err != nil { http.Error(w, err.Error(), 500); return }

	p := plan.ForService(service, f)
	b, _ := json.MarshalIndent(p, "", "  ")
	w.Header().Set("Content-Type", "application/json")
	w.Write(b)
}

func (s *Server) shadowTest(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()
	var req models.ShadowRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, err.Error(), 400); return
	}
	start := time.Now()
	res, err := shadow.Run(ctx, req)
	lat := time.Since(start)
	if err != nil {
		http.Error(w, err.Error(), 502); return
	}
	metrics.ShadowRequests.Inc()
	metrics.ShadowLatency.Observe(float64(lat.Milliseconds()))
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(res)
}
