#!/usr/bin/env bash
# The UI side of the CI fast tier for make ci-local: check, lint, vitest, build and the
# Playwright suite against the production bundle. Runs in the Playwright image of the
# version in ui/package.json with the source snapshot in /src. The checks run next to the
# Playwright suite, which builds its own mock bundle.
set -u
export JOB=ui
# shellcheck source=dev/ci/steps.sh
. /src/dev/ci/steps.sh
cd /src/ui || exit 1

deps() {
    local stamp
    stamp="$(node --version) $(sha256sum package-lock.json | cut -d' ' -f1)"
    if [ -f node_modules/.ci-local-stamp ] && [ "$(cat node_modules/.ci-local-stamp)" = "$stamp" ]; then
        echo "node_modules is current ($stamp)"
        return 0
    fi
    npm ci --ignore-scripts --no-audit --no-fund && echo "$stamp" > node_modules/.ci-local-stamp
}

checks() {
    step api-types npm run api-types:check
    step check npm run check
    step lint npm run lint
    step vitest npm test
    step build npm run build
}

step deps deps || finish
background checks checks
step e2e npx playwright test || cp -r e2e/results /ci-out/e2e-results 2> /dev/null
finish
