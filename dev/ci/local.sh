#!/usr/bin/env bash
# make ci-local / make ci-local-full: the CI jobs in Linux containers, in parallel.
#
#   dev/ci/local.sh          the fast tier (what every pull request runs)
#   dev/ci/local.sh --full   the fast tier plus the gate and the full-tier tests
#
# Each job gets a snapshot of the working tree (tracked and untracked files, as git
# ls-files lists them; ignored files such as local captures are left out, as in a CI
# checkout), so the host's .venv, ui/node_modules and build output are never used or
# changed. Dependencies and caches live in named Docker volumes (ovenbird-ci-<arch>-*), so
# the second run is fast; `docker volume rm` them to start clean. Logs are kept in a temp
# directory printed at the end. Exits non-zero when any step failed.
#
# The containers run on the machine's own architecture (an emulated amd64 Chromium is about
# ten times slower and makes the e2e timings meaningless), whatever DOCKER_DEFAULT_PLATFORM
# says; CI_LOCAL_PLATFORM=linux/amd64 forces CI's architecture.
set -u

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
FULL=0
[ "${1:-}" = "--full" ] && FULL=1
OUT=$(mktemp -d "${TMPDIR:-/tmp}/ovenbird-ci-local.XXXXXX")
PLAYWRIGHT=$(sed -n 's/.*"@playwright\/test": *"\([^"]*\)".*/\1/p' "$ROOT/ui/package.json")
UI_IMAGE=mcr.microsoft.com/playwright:v$PLAYWRIGHT-noble
SMOKE_IMAGE=ovenbird:ci-local
case "$(uname -m)" in
    arm64 | aarch64) NATIVE=linux/arm64 ;;
    *) NATIVE=linux/amd64 ;;
esac
PLATFORM=${CI_LOCAL_PLATFORM:-$NATIVE}
ARCH=${PLATFORM#linux/}
VOLUME=ovenbird-ci-$ARCH
PY_IMAGE=ovenbird-ci-python:$ARCH
TAG=$$
JOBS="python ui image"
START=$SECONDS

cleanup() {
    for job in $JOBS; do
        docker rm -f "ovenbird-ci-$job-$TAG" > /dev/null 2>&1
    done
}
trap 'cleanup; exit 130' INT TERM

snapshot() {
    (
        cd "$ROOT" || exit 1
        git ls-files -z -co --exclude-standard --deduplicate \
            | while IFS= read -r -d '' path; do
                if [ -e "$path" ] || [ -L "$path" ]; then printf '%s\0' "$path"; fi
            done \
            | COPYFILE_DISABLE=1 tar --null -T - -cf -
    ) > "$OUT/src.tar"
}

container() {
    local job=$1 image=$2 script=$3
    shift 3
    docker run --rm -i --name "ovenbird-ci-$job-$TAG" --init --platform "$PLATFORM" \
        -e CI=true -e FULL="$FULL" -e TZ=UTC \
        -v "$OUT:/ci-out" "$@" "$image" \
        bash -c "mkdir -p /src && tar -xf - -C /src && exec bash /src/dev/ci/$script" \
        < "$OUT/src.tar"
}

python_job() {
    container python "$PY_IMAGE" python-job.sh \
        --tmpfs /tmp:exec,size=8g \
        -v "$VOLUME-venv:/src/.venv" \
        -v "$VOLUME-uv-cache:/cache/uv" \
        -v "$VOLUME-uv-python:/cache/python" \
        -v "$VOLUME-tool-cache:/cache/tools" \
        -e UV_CACHE_DIR=/cache/uv -e UV_PYTHON_INSTALL_DIR=/cache/python \
        -e UV_LINK_MODE=copy -e MYPY_CACHE_DIR=/cache/tools/mypy \
        -e RUFF_CACHE_DIR=/cache/tools/ruff
}

ui_job() {
    container ui "$UI_IMAGE" ui-job.sh --ipc=host \
        -v "$VOLUME-node-modules:/src/ui/node_modules" \
        -v "$VOLUME-npm-cache:/root/.npm"
}

image_job() {
    local start=$SECONDS status=ok
    echo "===== image: build the runtime target, then .github/scripts/image_smoke.sh ====="
    if docker build --platform "$PLATFORM" --target runtime -t "$SMOKE_IMAGE" "$ROOT" \
        && DOCKER_DEFAULT_PLATFORM="$PLATFORM" "$ROOT/.github/scripts/image_smoke.sh" "$SMOKE_IMAGE" 18099; then
        :
    else
        status=FAILED
    fi
    printf 'smoke %s %s\n' "$status" "$((SECONDS - start))" >> "$OUT/image.steps"
    [ "$status" = ok ]
}

run() {
    local job=$1 start=$SECONDS
    "${job}_job" > "$OUT/$job.log" 2>&1
    echo $? > "$OUT/$job.rc"
    echo "$job finished: $( [ "$(cat "$OUT/$job.rc")" = 0 ] && echo ok || echo FAILED ) after $((SECONDS - start)) s"
}

echo "ovenbird ci-local ($([ "$FULL" = 1 ] && echo "fast + full tier" || echo "fast tier")), logs in $OUT"
snapshot || { echo "could not snapshot the working tree"; exit 1; }
echo "preparing the images ($PLATFORM, Playwright $PLAYWRIGHT)"
docker build -q --platform "$PLATFORM" -t "$PY_IMAGE" - < "$ROOT/dev/ci/python.Dockerfile" > /dev/null || exit 1
if [ "$(docker image inspect -f '{{.Os}}/{{.Architecture}}' "$UI_IMAGE" 2> /dev/null)" != "$PLATFORM" ]; then
    docker pull -q --platform "$PLATFORM" "$UI_IMAGE" > /dev/null || exit 1
fi

for job in $JOBS; do
    run "$job" &
done
wait

echo
echo "summary ($((SECONDS - START)) s wall clock)"
failed=0
for job in $JOBS; do
    rc=$(cat "$OUT/$job.rc" 2> /dev/null || echo 1)
    [ "$rc" = 0 ] || failed=1
    if [ -f "$OUT/$job.steps" ]; then
        while read -r name status seconds; do
            printf '  %-7s %-14s %-7s %4s s\n' "$job" "$name" "$status" "$seconds"
        done < "$OUT/$job.steps"
    fi
    if [ "$rc" != 0 ]; then
        printf '  %-7s %-14s exit %s, the failures and the last log lines (%s):\n' "$job" "" "$rc" "$OUT/$job.log"
        grep -aE '===== .*: FAILED|image smoke:|^ +✘|^FAILED |^ERROR ' "$OUT/$job.log" | head -n 30 | sed 's/^/      /'
        echo "      ..."
        tail -n 12 "$OUT/$job.log" | sed 's/^/      /'
        [ -d "$OUT/e2e-results" ] && echo "      Playwright error context: $OUT/e2e-results"
    fi
done
if [ "$failed" = 0 ]; then
    echo "ci-local: all green"
else
    echo "ci-local: FAILED (logs in $OUT)"
fi
exit "$failed"
