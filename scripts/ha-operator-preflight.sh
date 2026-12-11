#!/bin/sh
# Read-only, allowlisted HA Supervisor inventory. Never print raw API data.
set +x
set -eu
fail() { printf '%s\n' "$1" >&2; exit 1; }
command -v ha >/dev/null 2>&1 || fail 'Home Assistant CLI (ha) required.'
command -v jq >/dev/null 2>&1 || fail 'jq required.'
ha_read() { ha "$@" --raw-json --no-progress 2>/dev/null; }
# Use the modern CLI command, with the older name as a compatibility fallback.
app_read() { ha_read apps "$@" || ha_read addons "$@"; }

apps_raw=$(app_read) || fail 'Cannot read installed apps; no raw output shown.'
apps=$(printf '%s\n' "$apps_raw" | jq -cse '
  def version: if type == "string" and test("^[A-Za-z0-9._+-]{1,64}$") then . else null end;
  if length != 1 or .[0].result != "ok" or (.[0].data.addons | type) != "array" then error("invalid app list") else .[0].data.addons end
  | map(select(.installed != false and (.version | type) == "string")
    | select((.slug | type) == "string" and (.slug | test("^([a-z0-9]+_)?(gitea|gitea_mcp|gitea_runner|vaultwarden|cloudflared_auth)$")))
    | {slug, kind: (.slug | capture("^([a-z0-9]+_)?(?<kind>gitea|gitea_mcp|gitea_runner|vaultwarden|cloudflared_auth)$").kind), installed: (.version | version), available: (.version_latest | version)})
' 2>/dev/null) || fail 'Unexpected app-list response; no raw output shown.'
unset apps_raw

core='{"status":"unavailable"}'
if raw=$(ha_read core info); then
  core=$(printf '%s\n' "$raw" | jq -cse '
    if length != 1 or .[0].result != "ok" or (.[0].data | type) != "object" then error("invalid core info") else .[0].data end
    | {status:"ok", version:(.version | if type == "string" and test("^[A-Za-z0-9._+-]{1,64}$") then . else null end), ssl:(.ssl | if type == "boolean" then . else null end)}
  ' 2>/dev/null) || core='{"status":"unavailable"}'
fi
unset raw

cloud_summary() {
  slug=$1
  if raw=$(app_read info "$slug"); then
    if report=$(printf '%s\n' "$raw" | jq -cse --arg slug "$slug" '
      def present: if type == "string" then length > 0 else false end;
      def scheme: if type != "string" or . == "" then "unset" elif startswith("https://") then "https" elif startswith("http://") then "http" else "other" end;
      def policy($p): {skip_verify:(.[$p+"origin_tls_skip_verify"] | if . == null or type == "boolean" then . else "invalid" end), name_configured:(.[$p+"origin_tls_server_name"] | present), ca_configured:(.[$p+"origin_tls_ca"] | present)};
      def auth: if (.bearer_token | present) then (if (.basic_auth_username | present) or (.basic_auth_password | present) then "conflict" else "bearer" end) elif (.basic_auth_username | present) and (.basic_auth_password | present) then "basic" elif (.basic_auth_username | present) or (.basic_auth_password | present) then "incomplete_basic" else "none" end;
      if length != 1 or .[0].result != "ok" or (.[0].data.options | type) != "object" then error("invalid app info") else .[0].data.options end
      # Supervisor deliberately returns {} for options of another app when
      # the caller lacks permission. Never interpret redaction as local mode.
      | if length == 0 then error("empty or redacted options") else . end
      | if (.tunnel_token != null and (.tunnel_token | type) != "string") then error("invalid tunnel token type") else . end
      | if (.additional_hosts != null and (.additional_hosts | type) != "array") or any((.additional_hosts // [])[]; type != "object") then error("invalid routes") else . end
      | {slug:$slug,status:"ok",mode:(if (.tunnel_token | present) then "remote" else "local" end), ha_route_configured:(.external_hostname | present), ha_tls:policy("ha_"), catch_all:{scheme:(.catch_all_service | scheme), nginx_proxy_manager:(.nginx_proxy_manager == true),tls:policy("catch_all_")}, additional_hosts:((.additional_hosts // []) | to_entries | map({route:(.key+1),scheme:(.value.service | scheme),auth:(.value | auth),tls:(.value | policy(""))}))}
    ' 2>/dev/null); then
      printf '%s\n' "$report"
      return
    fi
  fi
  jq -cn --arg slug "$slug" '{slug:$slug,status:"unavailable"}'
}
{
  printf '%s\n' "$core" "$apps"
  printf '%s\n' "$apps" | jq -r '.[] | select(.kind == "cloudflared_auth") | .slug' | while IFS= read -r slug; do
    cloud_summary "$slug"
  done
} | jq -s '{core:.[0],apps:.[1],cloudflared:.[2:]}'
