#!/usr/bin/env bash
# Consume only job states and validated scope flags. Unknown or missing states fail.
set -eu
[[ "$CHANGES" == success && "$CHECKS" == success ]]
case "$AUDIT/$SECURITY_AUDIT" in
  true/success|false/skipped) ;;
  *) exit 1 ;;
esac
case "$CODE/$FULL" in
  true/true) expected=success; integration=success ;;
  true/false) expected=success; integration=skipped ;;
  false/false) expected=skipped; integration=skipped ;;
  *) exit 1 ;;
esac
[[ "$BACKEND" == "$expected" && "$FRONTEND" == "$expected" ]]
[[ "$CLUSTER" == "$integration" && "$BROWSER" == "$integration" ]]
