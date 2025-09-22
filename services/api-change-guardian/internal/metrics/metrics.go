
package metrics

import "github.com/prometheus/client_golang/prometheus"

var (
	SchemaDriftTotal = prometheus.NewCounter(prometheus.CounterOpts{
		Name: "apiguardian_schema_drift_total",
		Help: "Total number of detected schema drift findings",
	})
	ShadowRequests = prometheus.NewCounter(prometheus.CounterOpts{
		Name: "apiguardian_shadow_requests_total",
		Help: "Total shadow requests executed",
	})
	ShadowLatency = prometheus.NewSummary(prometheus.SummaryOpts{
		Name: "apiguardian_shadow_latency_ms",
		Help: "Latency of shadow requests (ms)",
	})
)

func Register() {
	prometheus.MustRegister(SchemaDriftTotal, ShadowRequests, ShadowLatency)
}
