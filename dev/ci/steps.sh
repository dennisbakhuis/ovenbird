# shellcheck shell=bash
# Step helpers for the make ci-local jobs, sourced by python-job.sh and ui-job.sh.
# Every step runs even after an earlier one failed (as separate CI jobs would), its result
# goes to /ci-out/<job>.steps and the job exits non-zero when any step failed.

step() {
    local name=$1 start=$SECONDS status=ok
    shift
    echo
    echo "===== $JOB: $name ====="
    "$@" || status=FAILED
    printf '%s %s %s\n' "$name" "$status" "$((SECONDS - start))" >> "/ci-out/$JOB.steps"
    echo "===== $JOB: $name: $status ($((SECONDS - start)) s) ====="
    [ "$status" = ok ]
}

# Run a command (usually a step) in the background with its own log, appended to the job
# log by settle: background NAME COMMAND...
background() {
    local name=$1
    shift
    "$@" > "/tmp/step-$name.log" 2>&1 &
    BACKGROUND="${BACKGROUND:-} $name"
}

settle() {
    wait
    for name in ${BACKGROUND:-}; do
        cat "/tmp/step-$name.log"
    done
    BACKGROUND=
}

finish() {
    settle
    ! grep -q ' FAILED ' "/ci-out/$JOB.steps" 2> /dev/null
    exit $?
}
