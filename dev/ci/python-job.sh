#!/usr/bin/env bash
# The Python side of the CI fast tier (and with FULL=1 the full tier) for make ci-local.
# Runs in dev/ci/python.Dockerfile with the source snapshot in /src. The light checks run
# next to the tests, the tests use every core.
set -u
export JOB=python
# shellcheck source=dev/ci/steps.sh
. /src/dev/ci/steps.sh
cd /src || exit 1

broker() {
    printf 'listener 1883 127.0.0.1\nallow_anonymous true\n' > /tmp/mosquitto.conf
    mosquitto -c /tmp/mosquitto.conf -d && sleep 0.5 \
        && python3 -c "import socket; socket.create_connection(('127.0.0.1', 1883), 5).close()"
}

lint() {
    uv run ruff check . && uv run python .github/scripts/check_docstrings.py && uv run ruff format --check .
}

shards() {
    uv run python .github/scripts/check_shards.py --shards 3 -m "not gate and not full" \
        && uv run python .github/scripts/check_shards.py --shards 4 -m "gate or full"
}

step version python3 .github/scripts/check_version.py
step sync uv sync --all-packages --frozen || finish
background lint step lint lint
background typecheck step typecheck uv run mypy packages capture/src
background golden step golden make golden-check
background mcp-catalogue step mcp-catalogue uv run --frozen --package ovenbird-mcp python -m ovenbird_mcp.catalogue --check ui/src/lib/mcp/tools.gen.json
background shard-check step shard-check shards
step broker broker
export OVENBIRD_TEST_MQTT=127.0.0.1:1883
step test uv run pytest -n auto -m "not gate and not full" -p no:cacheprovider
settle
if [ "${FULL:-0}" = 1 ]; then
    background golden-advise step golden-advise make golden-advise-check
    step full uv run pytest -m "gate or full" -p no:cacheprovider
    settle
fi
finish
