#!/bin/sh
set -eu
cd "$(dirname "$0")"

TAG="${1:-}"
case "$TAG" in
  sha-????????????????????????????????????????) ;;
  *) echo "Usage: sh deploy.sh sha-<40-character SHA>" >&2; exit 2 ;;
esac

PREV=$(sed -n 's/^APP_TAG=//p' .env)
DOMAIN=$(sed -n 's/^DOMAIN=//p' .env)

sed -i.bak "s/^APP_TAG=.*/APP_TAG=$TAG/" .env
rm -f .env.bak

if ! docker compose pull app; then
  sed -i.bak "s/^APP_TAG=.*/APP_TAG=$PREV/" .env
  rm -f .env.bak
  echo "Pull failed. Restored tag: $PREV" >&2
  exit 1
fi

if ! docker compose up -d --wait --wait-timeout 120 app; then
  echo "Application is not healthy. Rollback: sh deploy.sh $PREV" >&2
  exit 1
fi

INSECURE=$(sed -n 's/^CURL_INSECURE=//p' .env)
set -- -sS -o /dev/null -w '%{http_code}' \
  --resolve "$DOMAIN:443:127.0.0.1"

if [ "$INSECURE" = "1" ]; then
  set -- "$@" -k
fi

N=1
CODE=$(curl "$@" "https://$DOMAIN/health" 2>/dev/null || true)

while [ "$CODE" != "200" ] && [ "$N" -lt 15 ]; do
  sleep 2
  N=$((N + 1))
  CODE=$(curl "$@" "https://$DOMAIN/health" 2>/dev/null || true)
done

if [ "$CODE" != "200" ]; then
  CODE=$(curl "$@" "https://$DOMAIN/health" || true)
fi

echo "Previous: $PREV"
echo "Current: $TAG, health through proxy: $CODE"

if [ "$INSECURE" = "1" ]; then
  echo "Temporary certificate: verification disabled by CURL_INSECURE=1"
fi

[ "$CODE" = "200" ]
