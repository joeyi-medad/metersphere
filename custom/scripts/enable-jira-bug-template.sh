#!/usr/bin/env bash
set -euo pipefail

# Switch a MeterSphere project's default bug template to the plugin-provided
# Jira template so synced Jira bugs store and display Jira fields/custom fields.
# Override MS_BASE_URL / MS_USERNAME / MS_PASSWORD / MS_PROJECT_ID as needed.

BASE_URL="${MS_BASE_URL:-http://localhost:8081}"
USERNAME="${MS_USERNAME:-admin}"
PASSWORD="${MS_PASSWORD:-metersphere}"
PROJECT_ID="${MS_PROJECT_ID:-100001100001}"

TMP_JSON="$(mktemp)"
trap 'rm -f "$TMP_JSON"' EXIT

curl -sS -X POST "$BASE_URL/login" \
  -H 'Content-Type: application/json' \
  --data "$(USERNAME="$USERNAME" PASSWORD="$PASSWORD" python3 - <<'PY'
import json, os
print(json.dumps({"username": os.environ["USERNAME"], "password": os.environ["PASSWORD"]}))
PY
)" > "$TMP_JSON"

SESSION_ID="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print((d.get("data") or {}).get("sessionId", ""))' "$TMP_JSON")"
CSRF_TOKEN="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print((d.get("data") or {}).get("csrfToken", ""))' "$TMP_JSON")"

if [ -z "$SESSION_ID" ]; then
  echo "Login failed: $(cat "$TMP_JSON")" >&2
  exit 1
fi

RESPONSE="$(curl -sS -X GET "$BASE_URL/project/template/set-default/$PROJECT_ID/jira" \
  -H "X-AUTH-TOKEN: $SESSION_ID" \
  -H "CSRF-TOKEN: $CSRF_TOKEN")"
echo "$RESPONSE"
echo "Project $PROJECT_ID default bug template is now 'jira'. Run a full bug sync to populate existing Jira bugs."
