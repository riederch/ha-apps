#!/usr/bin/env bash
# Real host-mode Gitea Actions checkout, using only synthetic credentials/data.
set -euo pipefail
[[ "$(printenv GITHUB_ACTIONS || true)" == true ]]
root="$(mktemp -d "$RUNNER_TEMP/runner-checkout.XXXXXX")"
name="runner-checkout-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
network="$name"
server="$name-gitea"
runner="$name-runner"
image="$name:local"
gitea_image="ghcr.io/alexbelgium/gitea-amd64:1.27.2"
action_sha=fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09
password="$(openssl rand -hex 24)"
registration="$(openssl rand -hex 32)"
base="http://fixture-gitea:3000"
username="fixture"
cleanup() {
  local rc=$?
  if (( rc != 0 )); then
    docker logs --tail 100 "$runner" 2>/dev/null || true
    docker logs --tail 100 "$server" 2>/dev/null || true
  fi
  docker rm -f "$runner" "$server" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
  docker image rm "$image" >/dev/null 2>&1 || true
  [[ "$root" == "$RUNNER_TEMP"/runner-checkout.* ]] && sudo -n rm -rf -- "$root"
  return "$rc"
}
trap cleanup EXIT
mkdir -p "$root/state/gitea/conf" "$root/state/gitea/custom" "$root/state/git" "$root/runner" "$root/public-action" "$root/git-home"
# Fetch only a public, immutable source revision before entering the isolated
# network. No GitHub Actions token, credential helper or project data.
safe_git() {
  env -i PATH="$PATH" HOME="$root/git-home" GIT_CONFIG_NOSYSTEM=1 \
    GIT_TERMINAL_PROMPT=0 git "$@"
}
safe_git -C "$root/public-action" init -q
safe_git -C "$root/public-action" fetch --no-tags \
  https://github.com/actions/checkout.git "$action_sha"
safe_git -C "$root/public-action" checkout -q --detach FETCH_HEAD
test "$(safe_git -C "$root/public-action" rev-parse HEAD)" = "$action_sha"
grep -q 'using: node24' "$root/public-action/action.yml"
test -f "$root/public-action/dist/index.js"

docker pull --platform linux/amd64 "$gitea_image"
docker build --pull --build-arg BUILD_ARCH=amd64 -t "$image" gitea_runner
docker run --rm --network none --entrypoint node "$image" \
  -e 'console.log("Node.js", process.version); if (!process.version.startsWith("v24.")) process.exit(1)'
docker network create --internal "$network" >/dev/null

cat >"$root/state/gitea/conf/app.ini" <<EOF
APP_NAME = Synthetic checkout fixture
RUN_USER = git
RUN_MODE = prod
[server]
PROTOCOL = http
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = $base/
LOCAL_ROOT_URL = $base/
APP_DATA_PATH = /data/gitea
DISABLE_SSH = true
START_SSH_SERVER = false
[database]
DB_TYPE = sqlite3
PATH = /data/gitea/gitea.db
[repository]
ROOT = /data/git/repositories
DEFAULT_BRANCH = main
[security]
INSTALL_LOCK = true
SECRET_KEY = $(openssl rand -hex 32)
[service]
DISABLE_REGISTRATION = true
[actions]
ENABLED = true
[mailer]
ENABLED = false
[log]
MODE = console
LEVEL = Warn
EOF
sudo -n chown -R 1000:1000 "$root/state"
sudo -n chmod 0600 "$root/state/gitea/conf/app.ini"
cli='bin="$(command -v gitea || true)"; if [ -z "$bin" ]; then bin=/app/gitea/gitea; fi; test -x "$bin"; exec "$bin" --work-path /data/gitea --custom-path /data/gitea/custom --config /data/gitea/conf/app.ini "$@"'
server_args=(--cap-drop ALL --security-opt no-new-privileges --user 1000:1000
  -e HOME=/data/git -e USER=git -e LOGNAME=git
  --mount "type=bind,src=$root/state,dst=/data"
  --entrypoint /bin/sh)
docker run --rm --network none "${server_args[@]}" "$gitea_image" -ec "$cli" gitea-ci migrate
docker run --rm --network none "${server_args[@]}" "$gitea_image" -ec "$cli" gitea-ci \
  admin user create --username "$username" --password "$password" \
  --email fixture@example.invalid --admin --must-change-password=false
docker run -d --name "$server" --network "$network" --network-alias fixture-gitea \
  -e "GITEA_RUNNER_REGISTRATION_TOKEN=$registration" \
  "${server_args[@]}" \
  --mount "type=bind,src=$root/public-action,dst=/public-action,readonly" \
  "$gitea_image" -ec "$cli" gitea-ci web >/dev/null
api() {
  local endpoint="$1"
  shift
  docker exec "$server" curl --fail --silent --show-error --max-time 10 \
    --user "$username:$password" "$@" "$base/api/v1$endpoint"
}
ready=0
for i in $(seq 1 60); do
  if api /version 2>/dev/null | jq -e '.version | startswith("1.27.2")' >/dev/null; then ready=1; break; fi
  sleep 2
done
test "$ready" = 1

# Local public action mirror and synthetic private consumer. Push through the
# real Git HTTP interface; never touch a real repository or token.
api /user/repos -H 'Content-Type: application/json' --data \
  '{"name":"checkout","private":false,"auto_init":false,"default_branch":"main"}' >/dev/null
api /user/repos -H 'Content-Type: application/json' --data \
  '{"name":"consumer","private":true,"auto_init":false,"default_branch":"main"}' >/dev/null
api /repos/fixture/consumer -X PATCH -H 'Content-Type: application/json' \
  --data '{"has_actions":true}' >/dev/null
docker exec "$server" sh -ec '
  git -c safe.directory=/public-action -C /public-action push \
    "http://fixture:$1@fixture-gitea:3000/fixture/checkout.git" HEAD:refs/heads/main
' _ "$password" >/dev/null

# Scoped synthetic write credential for exactly the intentional push job.
# The token is stored in disposable Gitea Actions secret storage, not Git.
token="$(api /users/fixture/tokens -H 'Content-Type: application/json' \
  --data '{"name":"fixture-push","scopes":["write:repository"]}' | jq -er .sha1)"
api /repos/fixture/consumer/actions/secrets/FIXTURE_PUSH -X PUT \
  -H 'Content-Type: application/json' --data "$(jq -nc --arg data "$token" '{data:$data}')" >/dev/null
unset token

cat >"$root/runner/options.json" <<EOF
{"gitea_instance_url":"$base","registration_token":"$registration","runner_name":"synthetic-checkout","labels":["ha-runner:host"]}
EOF
chmod 600 "$root/runner/options.json"
# Exercise the exact HA app entrypoint, including token-file registration and
# clean-env.sh. Dummy HA variables must not survive into the job.
docker run -d --name "$runner" --network "$network" --cap-drop ALL \
  --security-opt no-new-privileges \
  -e SUPERVISOR_TOKEN=synthetic-must-not-leak -e HASSIO_TOKEN=synthetic-must-not-leak \
  --mount "type=bind,src=$root/runner,dst=/data" "$image" >/dev/null

mkdir -p "$root/state/git/consumer/.gitea/workflows"
cat >"$root/state/git/consumer/.gitea/workflows/checkout.yml" <<'YAML'
name: Checkout runtime compatibility
on:
  push:
    branches: [main]
jobs:
  read:
    runs-on: ha-runner
    permissions:
      code: read
    timeout-minutes: 3
    steps:
      - name: Node and isolation
        shell: sh
        run: |
          set -eu
          node -e 'if (process.versions.node.split(".")[0] !== "24") process.exit(1)'
          test -z "${SUPERVISOR_TOKEN:-}"
          test -z "${HASSIO_TOKEN:-}"
      - name: Pinned checkout, read-only
        uses: http://fixture-gitea:3000/fixture/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09
        with:
          github-server-url: http://fixture-gitea:3000
          token: ${{ gitea.token }}
          fetch-depth: 1
          persist-credentials: false
      - name: Validate read-only checkout
        shell: sh
        run: |
          set -eu
          test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
          test "$(cat fixture.txt)" = synthetic-only
          if git config --local --name-only --get-regexp '^http\..*\.extraheader
          echo 'PASS: read-only checkout'
  write:
    runs-on: ha-runner
    permissions:
      code: write
    timeout-minutes: 3
    steps:
      - name: Pinned checkout, explicitly authorized write
        uses: http://fixture-gitea:3000/fixture/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09
        with:
          github-server-url: http://fixture-gitea:3000
          token: ${{ secrets.FIXTURE_PUSH }}
          fetch-depth: 1
          persist-credentials: true
      - name: Push only a synthetic branch
        shell: sh
        run: |
          set -eu
          test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
          test "$(cat fixture.txt)" = synthetic-only
          # Push a tag, not a workflow-triggering branch.
          git push origin HEAD:refs/tags/checkout-fixture
          echo 'PASS: authorized synthetic push'
YAML
printf '%s\n' synthetic-only >"$root/state/git/consumer/fixture.txt"
sudo -n chown -R 1000:1000 "$root/state/git/consumer"
docker exec "$server" sh -ec '
  cd /data/git/consumer
  git init -q -b main
  git -c user.name=Fixture -c user.email=fixture@example.invalid add .
  git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm fixture
  git push "http://fixture:$1@fixture-gitea:3000/fixture/consumer.git" HEAD:refs/heads/main
' _ "$password" >/dev/null

# Gitea 1.27 exposes workflow runs and jobs through its Actions API.
run_id=""
for i in $(seq 1 120); do
  response="$(api /repos/fixture/consumer/actions/runs)"
  run_id="$(jq -r '.workflow_runs[0].id // empty' <<<"$response")"
  if [[ -n "$run_id" ]]; then
    detail="$(api "/repos/fixture/consumer/actions/runs/$run_id")"
    status="$(jq -r '.status' <<<"$detail")"
    if [[ "$status" == completed ]]; then
      jq '{id,status,conclusion}' <<<"$detail"
      jobs="$(api "/repos/fixture/consumer/actions/runs/$run_id/jobs")"
      jq '.jobs[] | {name,status,conclusion}' <<<"$jobs"
      jq -e '.conclusion == "success"' <<<"$detail" >/dev/null
      jq -e '(.jobs | length == 2) and all(.jobs[]; .conclusion == "success")' <<<"$jobs" >/dev/null
      api /repos/fixture/consumer/tags/checkout-fixture | jq -e '.name == "checkout-fixture"' >/dev/null
      echo 'PASS: actual Gitea host-mode read-only checkout and authorized synthetic push'
      exit 0
    fi
  fi
  sleep 2
done
echo "Synthetic checkout workflow did not complete (run $run_id)" >&2
exit 1
 >/dev/null; then
            echo 'Unexpected persisted HTTP authentication' >&2
            exit 1
          fi
          echo 'PASS: read-only checkout'
  write:
    runs-on: ha-runner
    permissions:
      code: write
    timeout-minutes: 3
    steps:
      - name: Pinned checkout, explicitly authorized write
        uses: http://fixture-gitea:3000/fixture/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09
        with:
          github-server-url: http://fixture-gitea:3000
          token: ${{ secrets.FIXTURE_PUSH }}
          fetch-depth: 1
          persist-credentials: true
      - name: Push only a synthetic branch
        shell: sh
        run: |
          set -eu
          test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
          test "$(cat fixture.txt)" = synthetic-only
          # Push a tag, not a workflow-triggering branch.
          git push origin HEAD:refs/tags/checkout-fixture
          echo 'PASS: authorized synthetic push'
YAML
printf '%s\n' synthetic-only >"$root/state/git/consumer/fixture.txt"
sudo -n chown -R 1000:1000 "$root/state/git/consumer"
docker exec "$server" sh -ec '
  cd /data/git/consumer
  git init -q -b main
  git -c user.name=Fixture -c user.email=fixture@example.invalid add .
  git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm fixture
  git push "http://fixture:$1@fixture-gitea:3000/fixture/consumer.git" HEAD:refs/heads/main
' _ "$password" >/dev/null

# Gitea 1.27 exposes workflow runs and jobs through its Actions API.
run_id=""
for i in $(seq 1 120); do
  response="$(api /repos/fixture/consumer/actions/runs)"
  run_id="$(jq -r '.workflow_runs[0].id // empty' <<<"$response")"
  if [[ -n "$run_id" ]]; then
    detail="$(api "/repos/fixture/consumer/actions/runs/$run_id")"
    status="$(jq -r '.status' <<<"$detail")"
    if [[ "$status" == completed ]]; then
      jq '{id,status,conclusion}' <<<"$detail"
      jobs="$(api "/repos/fixture/consumer/actions/runs/$run_id/jobs")"
      jq '.jobs[] | {name,status,conclusion}' <<<"$jobs"
      jq -e '.conclusion == "success"' <<<"$detail" >/dev/null
      jq -e '(.jobs | length == 2) and all(.jobs[]; .conclusion == "success")' <<<"$jobs" >/dev/null
      api /repos/fixture/consumer/tags/checkout-fixture | jq -e '.name == "checkout-fixture"' >/dev/null
      echo 'PASS: actual Gitea host-mode read-only checkout and authorized synthetic push'
      exit 0
    fi
  fi
  sleep 2
done
echo "Synthetic checkout workflow did not complete (run $run_id)" >&2
exit 1
