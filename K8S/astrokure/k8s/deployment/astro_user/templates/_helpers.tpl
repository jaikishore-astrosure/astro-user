{{/*
Expand the name of the chart.
*/}}
{{- define "astrokure.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "astrokure.fullname" -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- printf "%s-%s"  $name .Values.appGroup | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- define "astrokure.envconfigmap" -}}
{{- printf "astrokure-user-env-%s"  .Values.appGroup | trunc 63 | trimSuffix "-" -}}
{{- end -}}

