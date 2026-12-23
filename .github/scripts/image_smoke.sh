#!/usr/bin/env bash
# Smoke test of a built runtime image: --version, then the service through its real HTTP stack.
#
#   .github/scripts/image_smoke.sh IMAGE [PORT]
#
# Starts IMAGE with the login off on a throwaway data directory, waits for api/v1/health and
# requires 200 from a few read endpoints and the UI index. Prints the container log on a
# failure and always removes the container. Used by the CI image job and make ci-local.
set -u

IMAGE=${1:?usage: image_smoke.sh IMAGE [PORT]}
PORT=${2:-18099}
NAME="ovenbird-smoke-$$"
BASE="http://127.0.0.1:$PORT"
ENDPOINTS="api/v1/openapi.json api/v1/system/access api/v1/auth/me api/v1/auth/keys api/v1/config/schema /"

cleanup() {
    docker rm -f "$NAME" > /dev/null 2>&1
}
trap cleanup EXIT

fail() {
    echo "image smoke: $1"
    echo "----- container log -----"
    docker logs "$NAME" 2>&1 | tail -n 80
    exit 1
}

docker run --rm "$IMAGE" --version || { echo "image smoke: --version failed"; exit 1; }

docker run -d --name "$NAME" \
    -e OVENBIRD_AUTH=off -e OVENBIRD_HTTP_HOST=0.0.0.0 -e OVENBIRD_DATA_DIR=/tmp/obdata \
    -p "127.0.0.1:$PORT:8099" "$IMAGE" > /dev/null || { echo "image smoke: could not start $IMAGE"; exit 1; }

live=0
for _ in $(seq 1 60); do
    if curl -fsS -o /dev/null -H "Host: 127.0.0.1:$PORT" "$BASE/api/v1/health" 2> /dev/null; then
        live=1
        break
    fi
    [ "$(docker inspect -f '{{.State.Running}}' "$NAME" 2> /dev/null)" = true ] || fail "the container stopped"
    sleep 1
done
[ "$live" = 1 ] || fail "api/v1/health did not answer within 60 s"
echo "image smoke: api/v1/health is live"

failed=0
for path in $ENDPOINTS; do
    url="$BASE/${path#/}"
    result=$(curl -sS -o /dev/null -w '%{http_code} %{size_download}' -H "Host: 127.0.0.1:$PORT" "$url" 2>&1)
    echo "image smoke: GET /${path#/} -> $result"
    [ "${result%% *}" = 200 ] || failed=1
done
[ "$failed" = 0 ] || fail "an endpoint did not answer 200"
echo "image smoke: ok"
