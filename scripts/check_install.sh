#!/bin/sh
# Used by CI: confirm an installed jobdraft starts and answers.
set -eu
app=$1
"$app" --version
"$app" demo --no-browser --port 8431 &
server=$!
trap 'kill $server 2>/dev/null || true' EXIT
for _ in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:8431/health >/dev/null 2>&1; then
        curl -fsS http://127.0.0.1:8431/jobs | grep -q "Northwind Analytics"
        echo "demo answers"
        exit 0
    fi
    sleep 1
done
echo "the demo did not start" >&2
exit 1
