{{- define "prism.name" -}}{{ .Release.Name }}-prism{{- end -}}
{{- define "prism.sa" -}}{{ default (include "prism.name" .) .Values.serviceAccount.name }}{{- end -}}
{{- define "prism.image" -}}{{ .Values.image.repository }}:{{ .Values.image.tag }}{{- end -}}
