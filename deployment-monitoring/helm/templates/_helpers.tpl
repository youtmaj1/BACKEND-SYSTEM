{{/*
Expand the name of the chart.
*/}}
{{- define "scalable-backend.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "scalable-backend.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "scalable-backend.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "scalable-backend.labels" -}}
helm.sh/chart: {{ include "scalable-backend.chart" . }}
{{ include "scalable-backend.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "scalable-backend.selectorLabels" -}}
app.kubernetes.io/name: {{ include "scalable-backend.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "scalable-backend.serviceAccountName" -}}
{{- if .Values.security.serviceAccount.create }}
{{- default (include "scalable-backend.fullname" .) .Values.security.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.security.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
PostgreSQL fullname
*/}}
{{- define "scalable-backend.postgresql.fullname" -}}
{{- include "postgresql.primary.fullname" .Subcharts.postgresql }}
{{- end }}

{{/*
Redis fullname
*/}}
{{- define "scalable-backend.redis.fullname" -}}
{{- include "redis.fullname" .Subcharts.redis }}
{{- end }}

{{/*
Kafka fullname
*/}}
{{- define "scalable-backend.kafka.fullname" -}}
{{- include "kafka.fullname" .Subcharts.kafka }}
{{- end }}

{{/*
Database URL
*/}}
{{- define "scalable-backend.databaseUrl" -}}
{{- printf "postgresql://%s:%s@%s:%d/%s" .Values.postgresql.auth.username .Values.postgresql.auth.password (include "scalable-backend.postgresql.fullname" .) (.Values.postgresql.primary.service.ports.postgresql | int) .Values.postgresql.auth.database }}
{{- end }}

{{/*
Redis URL
*/}}
{{- define "scalable-backend.redisUrl" -}}
{{- printf "redis://%s:%d/0" (include "scalable-backend.redis.fullname" .) (.Values.redis.master.service.ports.redis | int) }}
{{- end }}

{{/*
Kafka Bootstrap Servers
*/}}
{{- define "scalable-backend.kafkaBootstrapServers" -}}
{{- printf "%s:%d" (include "scalable-backend.kafka.fullname" .) (.Values.kafka.service.ports.client | int) }}
{{- end }}
