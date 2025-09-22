{{- define "api-change-guardian.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{- define "api-change-guardian.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := include "api-change-guardian.name" . -}}
{{- if contains .Release.Name $name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end }}

{{- define "api-change-guardian.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{- define "api-change-guardian.selectorLabels" -}}
app.kubernetes.io/name: {{ include "api-change-guardian.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "api-change-guardian.labels" -}}
{{ include "api-change-guardian.selectorLabels" . }}
helm.sh/chart: {{ include "api-change-guardian.chart" . }}
app.kubernetes.io/version: {{ default .Chart.AppVersion .Values.image.tag | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "api-change-guardian.serviceAccountName" -}}
{{- $sa := .Values.serviceAccount | default dict -}}
{{- if ($sa.create | default true) -}}
{{- include "api-change-guardian.fullname" . -}}
{{- else -}}
{{- default (include "api-change-guardian.fullname" .) $sa.name -}}
{{- end -}}
{{- end }}
