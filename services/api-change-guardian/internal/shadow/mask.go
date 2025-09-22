
package shadow

func maskPII(m map[string]any) map[string]any {
	if m == nil { return nil }
	cpy := map[string]any{}
	for k, v := range m {
		if k == "email" || k == "phone" || k == "cardNumber" {
			cpy[k] = "***"
		} else {
			cpy[k] = v
		}
	}
	return cpy
}
