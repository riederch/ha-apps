#!/usr/bin/env bash
# Synthetic Gitea runtime migration rehearsal. Never uses the HA host or live data.
set -euo pipefail

[[ "$(printenv GITHUB_ACTIONS || true)" == true ]] || {
  echo "This rehearsal is restricted to an ephemeral GitHub Actions runner." >&2
  exit 1
}
source_version="$1"
target_version="$2"
arch="${3:-amd64}"
case "$arch" in
  amd64) platform=linux/amd64 ;;
  aarch64) platform=linux/arm64 ;;
  *) echo "Unsupported fixture architecture" >&2; exit 1 ;;
esac
[[ "$source_version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$target_version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$source_version" != "$target_version" ]]
root="$(mktemp -d "$RUNNER_TEMP/gitea-migration.XXXXXX")"
state="$root/state"
restored="$root/restored"
archive="$root/pre-upgrade.tar"
name="gitea-migration-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
username="migration-test"
password="$(openssl rand -hex 24)"
base_url="http://127.0.0.1:3000/api/v1"
repo_path="/data/git/repositories/migration-test/migration-fixture.git"
cleanup() {
  local rc=$?
  if (( rc != 0 )); then
    docker logs --tail 150 "$name" 2>/dev/null || true
  fi
  docker rm -f "$name" >/dev/null 2>&1 || true
  # Only remove the unique directory allocated for this CI fixture.
  if [[ "$root" == "$RUNNER_TEMP"/gitea-migration.* ]]; then
    sudo -n rm -rf -- "$root"
  fi
  return "$rc"
}
trap cleanup EXIT

pull_image() {
  local tag="$1"
  local ref="ghcr.io/alexbelgium/gitea-$arch:$tag"
  docker pull --platform "$platform" "$ref" >&2
  test "$(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$ref")" = "$platform"
  docker image inspect --format '{{json .RepoDigests}}' "$ref" >&2
  docker image inspect --format '{{.Id}}' "$ref"
}
old_image="$(pull_image "$source_version")"
new_image="$(pull_image "$target_version")"
test "$old_image" != "$new_image"

mkdir -p "$state/gitea/conf" "$state/gitea/custom" "$state/git" "$restored"
cat > "$state/gitea/conf/app.ini" <<EOF
APP_NAME = Synthetic Gitea migration fixture
RUN_USER = git
RUN_MODE = prod

[server]
PROTOCOL = http
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3000
ROOT_URL = http://127.0.0.1:3000/
LOCAL_ROOT_URL = http://127.0.0.1:3000/
APP_DATA_PATH = /data/gitea
DISABLE_SSH = true
START_SSH_SERVER = false
LFS_START_SERVER = false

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
ENABLED = false

[mailer]
ENABLED = false

[log]
MODE = console
LEVEL = Warn
EOF
sudo -n chown -R 1000:1000 "$state"
sudo -n chmod 0600 "$state/gitea/conf/app.ini"

# Invoke the actual Gitea binary from the HA image, bypassing the HA/S6 wrapper.
# The container has no external network, no host ports, no Docker socket,
# no Supervisor credentials and only the disposable fixture bind mount.
cli='bin="$(command -v gitea || true)"; if [ -z "$bin" ]; then bin=/app/gitea/gitea; fi; test -x "$bin"; exec "$bin" --work-path /data/gitea --custom-path /data/gitea/custom --config /data/gitea/conf/app.ini "$@"'
run_cli() {
  local image="$1" data="$2"
  shift 2
  docker run --platform "$platform" --rm --network none --cap-drop ALL --security-opt no-new-privileges \
    --user 1000:1000 -e HOME=/data/git -e USER=git -e LOGNAME=git \
    --mount "type=bind,src=$data,dst=/data" --entrypoint /bin/sh \
    "$image" -ec "$cli" gitea-ci "$@"
}
check_version() {
  local image="$1" data="$2" expected="$3" actual output
  output="$(run_cli "$image" "$data" --version 2>&1)"
  printf 'Runtime version response: %s\n' "$output"
  actual="$(awk 'tolower($1) == "gitea" && tolower($2) ~ /^version:?$/ {print $3; exit} tolower($1) == "version:" && NF > 1 {print $2; exit}' <<<"$output")"
  case "$actual" in
    "$expected"|"$expected"+*|"$expected"-*) ;;
    *) echo "Unexpected runtime version: $actual (expected $expected)" >&2; return 1 ;;
  esac
  echo "Verified Gitea binary: $actual"
}
start_web() {
  local image="$1" data="$2" expected="$3"
  docker run --platform "$platform" -d --name "$name" --init --network none --cap-drop ALL \
    --security-opt no-new-privileges --user 1000:1000 \
    -e HOME=/data/git -e USER=git -e LOGNAME=git \
    --mount "type=bind,src=$data,dst=/data" --entrypoint /bin/sh \
    "$image" -ec "$cli" gitea-ci web >/dev/null
  local version
  for i in $(seq 1 60); do
    if version="$(docker exec "$name" curl --fail --silent --max-time 2 "$base_url/version" 2>/dev/null)"; then
      if jq -e --arg v "$expected" '.version == $v or (.version | startswith($v + "+")) or (.version | startswith($v + "-"))' <<<"$version" >/dev/null; then
        echo "Verified running API: $expected"
        return
      fi
      echo "Unexpected running API version" >&2
      return 1
    fi
    sleep 2
  done
  echo "Gitea API did not become ready" >&2
  return 1
}
stop_web() {
  docker stop -t 30 "$name" >/dev/null
  docker rm "$name" >/dev/null
}
api() {
  local endpoint="$1"
  shift
  docker exec "$name" curl --fail --silent --show-error --max-time 15 \
    --user "$username:$password" "$@" "$base_url$endpoint"
}
check_sqlite() {
  sudo -n python3 - "$1/gitea/gitea.db" <<'PY'
import sqlite3
import sys
from pathlib import Path
path = Path(sys.argv[1])
assert path.is_file(), f"Missing SQLite fixture: {path}"
with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
    result = db.execute("PRAGMA integrity_check").fetchall()
    assert result == [("ok",)], result
print("SQLite integrity_check: ok")
PY
}
snapshot() {
  local user repo issue branch sha disk_sha
  user="$(api /user)"
  repo="$(api /repos/migration-test/migration-fixture)"
  issue="$(api /repos/migration-test/migration-fixture/issues/1)"
  branch="$(api /repos/migration-test/migration-fixture/branches/main)"
  jq -e '.id > 0 and .login == "migration-test"' <<<"$user" >/dev/null
  jq -e '.id > 0 and .private == true and .default_branch == "main"' <<<"$repo" >/dev/null
  jq -e '.id > 0 and .title == "Migration fixture issue" and .state == "open"' <<<"$issue" >/dev/null
  sha="$(jq -er '.commit.id | select(type == "string" and length > 0)' <<<"$branch")"
  docker exec "$name" git --git-dir="$repo_path" fsck --full --no-dangling >&2
  disk_sha="$(docker exec "$name" git --git-dir="$repo_path" rev-parse refs/heads/main)"
  test "$sha" = "$disk_sha"
  jq -Sc '{id,login}' <<<"$user"
  jq -Sc '{id,full_name,private,default_branch}' <<<"$repo"
  jq -Sc '{id,number,title,state}' <<<"$issue"
  printf '%s\n' "$sha"
}


git_transport_probe() {
  local expected_head
  expected_head="$(api /repos/migration-test/migration-fixture/branches/main | jq -er '.commit.id')"
  # An intentionally write-scoped fixture PAT is created before migration.
  # Confirm that it survives both migration and rollback and that a private
  # repository cannot be read anonymously. All traffic stays on loopback.
  docker exec "$name" sh -ec '
    set -eu
    export GIT_TERMINAL_PROMPT=0
    work="$(mktemp -d)"
    trap "rm -rf -- \"$work\"" EXIT
    url="http://127.0.0.1:3000/migration-test/migration-fixture.git"
    auth="$(printf "%s:%s" "$1" "$2" | base64 | tr -d "\n")"
    git_auth() {
      git -c credential.helper= -c "http.extraHeader=Authorization: Basic $auth" "$@"
    }
    if git -c credential.helper= ls-remote "$url" HEAD >/dev/null 2>&1; then
      echo "Anonymous private repository access unexpectedly succeeded" >&2
      exit 1
    fi
    git_auth clone --no-tags --single-branch --branch main "$url" "$work/repo"
    test "$(git -C "$work/repo" rev-parse HEAD)" = "$3"
    cd "$work/repo"
    git switch -c ci-migration-probe
    printf "%s\n" synthetic-transport-probe > transport-probe.txt
    git add transport-probe.txt
    git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm "synthetic transport probe"
    expected="$(git rev-parse HEAD)"
    git_auth push origin HEAD:refs/heads/ci-migration-probe
    test "$(git_auth ls-remote origin refs/heads/ci-migration-probe | cut -f1)" = "$expected"
    git_auth push origin :refs/heads/ci-migration-probe
    test -z "$(git_auth ls-remote origin refs/heads/ci-migration-probe)"
    test -z "$(git config --local --get-regexp "^http\..*\.extraheader$" || true)"
    echo "PASS: authenticated private Git clone and isolated push/delete; anonymous access refused"
  ' _ "$username" "$fixture_token" "$expected_head"
}

check_version "$old_image" "$state" "$source_version"
check_version "$new_image" "$state" "$target_version"
git_version="$(docker run --platform "$platform" --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --user 1000:1000 --entrypoint git "$new_image" --version | awk '{print $3}')"
[[ "$git_version" =~ ^[0-9]+\.[0-9]+\.[0-9]+ ]]
test "$(printf '%s\n' 2.25.0 "$git_version" | sort -V | head -1)" = 2.25.0
echo "Verified target Git: $git_version"

echo "=== Populate the old runtime ==="
run_cli "$old_image" "$state" migrate
run_cli "$old_image" "$state" admin user create --username "$username" \
  --password "$password" --email migration@example.invalid --admin --must-change-password=false
start_web "$old_image" "$state" "$source_version"
api /user/repos -H 'Content-Type: application/json' --data \
  '{"name":"migration-fixture","private":true,"auto_init":true,"default_branch":"main"}' \
  | jq -e '.private == true and .default_branch == "main"' >/dev/null
api /repos/migration-test/migration-fixture/issues -H 'Content-Type: application/json' \
  --data '{"title":"Migration fixture issue","body":"Synthetic test fixture"}' \
  | jq -e '.title == "Migration fixture issue"' >/dev/null
fixture_token="$(api /users/migration-test/tokens -H 'Content-Type: application/json' --data \
  '{"name":"migration-git-probe","scopes":["write:repository"]}' | jq -er .sha1)"
git_transport_probe
snapshot > "$root/before.jsonl"
stop_web
check_sqlite "$state"
sudo -n tar --numeric-owner -cpf "$archive" -C "$state" .

echo "=== Migrate a copy of the old runtime's state ==="
run_cli "$new_image" "$state" migrate
start_web "$new_image" "$state" "$target_version"
git_transport_probe
snapshot > "$root/after.jsonl"
cmp "$root/before.jsonl" "$root/after.jsonl"
stop_web
check_sqlite "$state"

echo "=== Restore the pre-migration archive in a separate directory ==="
sudo -n tar --numeric-owner -xpf "$archive" -C "$restored"
check_sqlite "$restored"
start_web "$old_image" "$restored" "$source_version"
git_transport_probe
snapshot > "$root/rollback.jsonl"
cmp "$root/before.jsonl" "$root/rollback.jsonl"
stop_web
check_sqlite "$restored"

{
  echo "### Synthetic SQLite runtime migration and rollback ($arch)"
  echo "- Source: $source_version; target: $target_version; target Git: $git_version."
  echo "- Actual HA image binaries; isolated container network, synthetic user, private repository and issue."
  echo "- SQLite integrity, authenticated API records and Git object/branch integrity preserved; old PAT authenticated private clone, isolated push/delete, and anonymous access rejection before migration, after migration and after restore."
  echo "- ARM64 uses QEMU on the CI host; no HA/S6 entrypoint, real HA data, external DB, live configuration, SSH, runner or production restore was tested."
} >> "$GITHUB_STEP_SUMMARY"
echo "Synthetic migration and rollback passed."
