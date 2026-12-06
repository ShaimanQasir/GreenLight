#!/bin/sh
set -e
: "${API_BASE_URL:=http://localhost:8000}"
: "${GOOGLE_CLIENT_ID:=}"
cat <<EOF > /usr/share/nginx/html/env-config.js
window.__APP_CONFIG__ = {
  API_BASE_URL: "${API_BASE_URL}",
  GOOGLE_CLIENT_ID: "${GOOGLE_CLIENT_ID}"
};
EOF
