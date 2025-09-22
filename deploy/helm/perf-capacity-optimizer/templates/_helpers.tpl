{{- define "perf-capacity-optimizer.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{- define "perf-capacity-optimizer.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := include "perf-capacity-optimizer.name" . -}}
{{- if contains .Release.Name $name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end }}

{{- define "perf-capacity-optimizer.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{- define "perf-capacity-optimizer.selectorLabels" -}}
app.kubernetes.io/name: {{ include "perf-capacity-optimizer.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "perf-capacity-optimizer.labels" -}}
{{ include "perf-capacity-optimizer.selectorLabels" . }}
helm.sh/chart: {{ include "perf-capacity-optimizer.chart" . }}
app.kubernetes.io/version: {{ default .Chart.AppVersion .Values.image.tag | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "perf-capacity-optimizer.serviceAccountName" -}}
{{- $sa := .Values.serviceAccount | default dict -}}
{{- if ($sa.create | default true) -}}
{{- include "perf-capacity-optimizer.fullname" . -}}
{{- else -}}
{{- default (include "perf-capacity-optimizer.fullname" .) $sa.name -}}
{{- end -}}
{{- end }}
