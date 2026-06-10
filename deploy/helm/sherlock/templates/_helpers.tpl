{{- define "sherlock.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "sherlock.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "sherlock.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
