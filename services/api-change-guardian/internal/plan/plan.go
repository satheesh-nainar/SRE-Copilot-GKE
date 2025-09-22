
package plan

import (
	"fmt"
	"time"

	"github.com/srecopilot/api-change-guardian/internal/models"
)

type Stage struct {
	Percent int    `json:"percent"`
	HoldFor string `json:"hold_for"`
}

type RolloutPlan struct {
	Service       string   `json:"service"`
	CreateV2      bool     `json:"create_v2"`
	KeepV1Weeks   int      `json:"keep_v1_weeks"`
	Stages        []Stage  `json:"stages"`
	ASMVirtualSvc string   `json:"asm_virtual_service_yaml"`
	Notes         []string `json:"notes"`
}

func ForService(service string, findings []models.Finding) RolloutPlan {
	createV2 := false
	for _, f := range findings {
		if f.Risk == models.RiskBreakingMajor { createV2 = true; break }
	}
	stages := []Stage{{1,"30m"},{5,"1h"},{20,"2h"},{50,"6h"},{100,"24h"}}
	yaml := ASMVirtualService(service)
	return RolloutPlan{
		Service: service,
		CreateV2: createV2,
		KeepV1Weeks: 4,
		Stages: stages,
		ASMVirtualSvc: yaml,
		Notes: []string{
			"Automatic halt if error-rate or p95 latency exceeds baseline by 20%.",
			fmt.Sprintf("Generated at %s", time.Now().Format(time.RFC3339)),
		},
	}
}

func ASMVirtualService(service string) string {
	return fmt.Sprintf(`apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: %s
  namespace: boutique
spec:
  hosts: ["%s"]
  http:
  - match:
    - uri:
        prefix: /v2
    route:
    - destination:
        host: %s-v2
        port: { number: 8080 }
      weight: 0
    - destination:
        host: %s
        port: { number: 8080 }
      weight: 100
`, service, service, service, service)
}
