#!/bin/sh
# Start the image with dummy credentials and wait for /health. No external calls are made.
set -eu
image="$1"
name=socimorrow-smoke
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" -p 127.0.0.1:3000:3000 \
  -e LLM_API_KEY=dummy -e ZEP_API_KEY=dummy \
  -e SOCIMORROW_USERNAME=ci -e SOCIMORROW_PASSWORD=ci-smoke-password-not-secret \
  "$image" >/dev/null
i=0
while [ "$i" -lt 60 ]; do
  if curl -fsS http://127.0.0.1:3000/health; then
    echo
    exit 0
  fi
  i=$((i + 1))
  sleep 2
done
docker logs "$name"
exit 1
