{{- define "prism.name" -}}{{ .Release.Name }}-prism{{- end -}}
{{- define "prism.sa" -}}{{ default (include "prism.name" .) .Values.serviceAccount.name }}{{- end -}}
{{- define "prism.image" -}}
{{- $repository := required "image.repository is required" .Values.image.repository -}}
{{- if and (hasKey .Values.image "digest") (ne .Values.image.digest "") -}}
{{- if not (regexMatch "^sha256:[0-9a-f]{64}$" (toString .Values.image.digest)) -}}
{{- fail "image.digest must be sha256 followed by a colon and 64 lowercase hexadecimal digits" -}}
{{- end -}}
{{- printf "%s@%s" $repository .Values.image.digest -}}
{{- else -}}
{{- printf "%s:%v" $repository (required "image.tag or image.digest is required" .Values.image.tag) -}}
{{- end -}}
{{- end -}}
