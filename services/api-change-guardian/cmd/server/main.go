package main

import (
	"context"
	"embed"
	"fmt"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/prometheus/client_golang/prometheus/promhttp"
	"go.uber.org/zap"

	"github.com/srecopilot/api-change-guardian/internal/config"
	"github.com/srecopilot/api-change-guardian/internal/httpapi"
	"github.com/srecopilot/api-change-guardian/internal/metrics"
)

//go:embed web/*
var webFS embed.FS

func main() {
	logger, _ := zap.NewProduction()
	defer logger.Sync()

	cfg := config.FromEnv()
	logger.Info("starting api-change-guardian", zap.Any("config", cfg))

	r := chi.NewRouter()
	metrics.Register()

	api, cleanup, err := httpapi.NewServer(cfg, logger)
	if err != nil {
		logger.Fatal("server init failed", zap.Error(err))
	}
	defer cleanup()

	// UI static
	// Serve embedded UI (as http.Handler, not its ServeHTTP func)
	ui := http.StripPrefix("/", http.FileServer(http.FS(webFS)))
	// Use wildcard so Chi forwards all subpaths to the file server
	r.Handle("/*", ui)
	// API
	r.Mount("/api", api)

	// Metrics & health
	r.Get("/-/health", func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(200); fmt.Fprint(w, "ok") })
	r.Handle("/-/metrics", promhttp.Handler())

	srv := &http.Server{
		Addr:              fmt.Sprintf(":%d", cfg.Port),
		Handler:           r,
		ReadHeaderTimeout: 15 * time.Second,
		ReadTimeout:       30 * time.Second,
		WriteTimeout:      60 * time.Second,
		IdleTimeout:       90 * time.Second,
	}

	go func() {
		logger.Info("http listening", zap.Int("port", cfg.Port))
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			logger.Fatal("http server error", zap.Error(err))
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop
	logger.Info("shutting down")

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	_ = srv.Shutdown(ctx)
}
