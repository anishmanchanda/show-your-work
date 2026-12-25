#!/bin/sh
# Rerun the agent live so Sentry gets real traces. Usage: ./send.sh          (v1, v2 and v3, once each)
#                                                         ./send.sh v3       (only the ones you name)
# It never replays saved runs. Each run needs the agy command line, signed in, and 2 to 4 minutes.
cd "$(dirname "$0")" || exit 1
if [ -z "${SENTRY_DSN:-}" ]; then
  echo 'SENTRY_DSN is not set, so nothing would reach Sentry. See "Send the traces to Sentry" in README.md.' >&2
  exit 1
fi
command -v agy >/dev/null || { echo "The agy command line is not installed." >&2; exit 1; }
[ -x .venv/bin/python ] || { echo "Create .venv first, see README.md." >&2; exit 1; }
export SENTRY_AGENT_HINTS=0  # the SDK's setup hint prints this machine's folder path, which would end up in a screen recording
[ $# -gt 0 ] || set -- v1 v2 v3
exec ./loop.sh "sentry-$(date +%Y%m%d-%H%M%S)" "$@"
