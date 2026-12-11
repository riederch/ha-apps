# Cloudflared Origin Auth

This app is based on `homeassistant-apps/app-cloudflared` and adds optional inbound Basic or Bearer access protection for entries in `additional_hosts`.

Protected hosts are routed by Cloudflared to a loopback-only Nginx proxy inside the app container. The proxy validates the client's `Authorization` header before forwarding the request to the configured origin service.

## Bearer authentication

```yaml
external_hostname: ha.example.com
additional_hosts:
  - hostname: api.example.com
    service: http://192.168.1.20:8080
    bearer_token: "my-secret-token"
```

A client must send:

```text
Authorization: Bearer my-secret-token
```

Requests without the exact token are rejected with HTTP 401.

## Basic authentication

```yaml
external_hostname: ha.example.com
additional_hosts:
  - hostname: service.example.com
    service: https://192.168.1.30:8443
    basic_auth_username: "alice"
    basic_auth_password: "secret"
```

Browsers receive an HTTP Basic authentication challenge and prompt for the configured username and password. Requests without valid credentials are rejected with HTTP 401.

## Compatibility and migration

Hosts without authentication options are passed through unchanged and use the same Cloudflared ingress path as upstream.

The update from `7.0.13-rch6` to `7.0.19-rch1` keeps all app option names and persistent tunnel paths unchanged. Existing `/data/cert.pem`, `/data/tunnel.json`, host definitions and Basic/Bearer credentials are therefore reused without conversion. The new upstream base contains the Home-Assistant HTTP storage handling from Cloudflared 7.0.19; the local authentication overlay remains additive.

### Update from 7.0.19-rch1 to 7.0.21-rch1

The upstream base moves to `homeassistant-apps/app-cloudflared` 7.0.21
(cloudflared `2026.10.7`). The upstream prepare script is identical to
the 7.0.19 release, so the existing locally added Basic/Bearer auth overlay
and all app option names remain unchanged. Persistent tunnel files under
`/data` are reused.

Before upgrading, create a Home Assistant app backup. After upgrading,
verify tunnel reconnect, a protected Basic host (401 without credentials),
a protected Bearer host (401 without credentials), authorized access, and an
unprotected route. Reverting only the app image does not roll back tunnel
configuration changes made outside the app.

**Security boundary:** This release does not modify the existing
`proxy_ssl_verify off` behavior for proxied HTTPS origins; verify origin
trust configuration in a separate hardening change. Cloudflared upstream also
sets `noTLSVerify` on ingress origin requests. The app's local credentials
are only enforced for locally managed tunnels; with `tunnel_token` (remotely
managed), Cloudflare's remote ingress/access policy is authoritative.

Protected hosts currently require an `http://` or `https://` origin URL consisting only of scheme, host and optional port. URL paths in `service` are rejected for protected hosts.

`bearer_token` and Basic authentication are mutually exclusive for a host. For Basic authentication both `basic_auth_username` and `basic_auth_password` are required.

As in the upstream app, setting `tunnel_token` selects Cloudflare remotely managed tunnel mode and causes the local ingress options to be ignored. Consequently, `additional_hosts` and the access-protection fields in this app are only effective for locally managed tunnel configuration.

For rollback details see [`../MIGRATIONS.md`](../MIGRATIONS.md).

The `7.0.19-rch1` update uses the upstream app's cloudflared `2026.10.3` and includes the certificate trust fix relating to compromised eMudhra intermediate CAs. The upstream prepare script is imported unchanged under its guarded entrypoint to prevent a Bash parse failure. Test protected and unprotected routes after upgrading.

## Security notes

- The authentication proxy listens only on `127.0.0.1` inside the app container.
- Client credentials are checked at the local proxy before access to the origin is allowed.
- The client `Authorization` header is removed before forwarding to the protected origin service.
- Authentication fields are removed before the generated Cloudflared configuration is written.
- The upstream debug statement that prints complete `additional_hosts` entries is redacted so configured credentials are not emitted to the app log.
- Password and token fields use the Home Assistant `password` schema type.

## Fail-closed authentication safeguards (7.0.21-rch2)

- The upstream entrypoint exits immediately for `tunnel_token` (remote-managed)
  tunnels. A new pre-entrypoint check therefore refuses to start when a
  remotely managed tunnel is combined with Basic/Bearer credentials in
  `additional_hosts`. This prevents an apparently protected but unprotected
  external service. Configure the required authentication in **Cloudflare Access**
  for remote-managed tunnels, or use a locally managed tunnel.
- Each protected hostname must now appear **exactly once** in the generated
  Cloudflared ingress list and point to its corresponding loopback Nginx proxy.
  Missing, duplicate, or shadowed ingress rules stop startup.
- Locally managed, correctly configured routes retain the same behavior,
  credentials and data paths. Nginx HTTPS-origin certificate validation is
  **not** modified in this change; see the separate security-hardening issue.
- The new unit tests cover remote/local modes, Basic/Bearer conflict, several
  protected routes, partial/duplicate ingress, and missing configuration.
  Runtime verification still requires an actual protected-service test.

Rollback: stop the app and reinstall `7.0.21-rch1`; note that doing so also
removes these fail-closed checks. Retain `/data` and test protected ingress
again before reconnecting external clients.

## Runtime verification

On startup the app verifies that:

1. the local authentication proxy configuration is valid,
2. protected additional hosts were rewritten to loopback proxy routes in `/tmp/config.json`, and
3. each configured loopback authentication proxy port is actually listening before Cloudflared starts.

The log therefore contains explicit lines such as:

```text
Enabled basic access protection for service.example.com via 127.0.0.1:19080
Verified 1 protected ingress route(s) in Cloudflared config
Verified authentication proxy listener on 127.0.0.1:19080
```

If any of these stages fails, the app stops instead of starting with an unprotected route.

## Upstream

Current overlay base: `homeassistant-apps/app-cloudflared` 7.0.23.
Cloudflared runtime: `2026.11.2`.


## 2026-12-09 – Cloudflared Origin Auth `7.0.21-rch2` → `7.0.23-rch1`

- Base app `7.0.23` includes cloudflared `2026.11.2`; upstream prepare script content matches v7.0.21. Preserve local fail-closed guards, credential redaction, app options, protected loopback routes and persistent tunnel files.
- Require both architecture builds, prepare-import and auth regression tests. Back up before installation; verify 401 for missing/invalid Basic and Bearer credentials, valid access, unprotected access, tunnel reconnect and rejection of remote tunnel with local auth. Origin TLS verification (#41) remains unchanged.
- Rollback: stop app, restore `7.0.21-rch2` and matching app data; verify protected ingress before reconnecting clients.

Source: https://github.com/homeassistant-apps/app-cloudflared/releases/tag/v7.0.23


## Origin TLS verification (7.0.23-rch2 candidate)

HTTPS origins now verify certificate trust and name by default in both the
local authentication proxy and direct Cloudflared ingress. Public
client-to-Cloudflare TLS is independent of this origin trust boundary.
Existing HTTP origins retain their behavior. The previous version's global
`noTLSVerify: true` is replaced with explicit per-route policies; the
resulting ingress is validated again before startup.

**Migration before installation:** Inventory every HTTPS origin including
the default Home Assistant route and catch-all. Existing self-signed or
hostname-mismatched certificates may no longer work without configuration.

```yaml
additional_hosts:
  - hostname: api.example.com
    service: https://192.168.1.30:8443
    bearer_token: "example-placeholder"
    origin_tls_server_name: internal.example.com
    origin_tls_ca: internal-ca.pem
```

The expected certificate name is the origin host by default. Set
`origin_tls_server_name` to the DNS name in the origin certificate when
connecting via IP or an internal alias. A custom CA must be a readable
PEM file in the app's config directory (`/config/internal-ca.pem` in the
container); provide the trust anchor/required chain, never a private key.
Without this option the system trust store is used. A custom CA is not
accepted alongside a skip-verification exception.

For the generated Home Assistant route use the top-level
`ha_origin_tls_server_name`, `ha_origin_tls_ca`, and
`ha_origin_tls_skip_verify`; for an HTTPS catch-all use
`catch_all_origin_tls_server_name`, `catch_all_origin_tls_ca`, and
`catch_all_origin_tls_skip_verify`. The top-level fields must not be set
for absent or non-HTTPS origins. `origin_tls_skip_verify: true` (or its
top-level counterparts) is an explicit, logged, temporary compatibility
exception only. Prefer trusted certificates. For remote-managed tunnels,
origin trust and access policy are managed on the Cloudflare side. The app
refuses to start if a remote tunnel token is combined with explicit local
origin TLS options for any route (including `skip_verify: false`). Remove
those options rather than relying on a policy that would never be applied.
Unset/null options and empty optional names/CA fields are accepted.

The protected proxy still strips the Authorization header; token matching
is now case-sensitive and its config is private from creation. Listener
checks inspect only generated listen directives, not arbitrary origin URLs.

**Acceptance:** Run the automated TLS/auth matrix plus a real configuration
inventory, tunnel reconnect, HA/default/catch-all and protected routes,
WebSocket/streamable HTTP. Backup before changing options. No automatic
deployment. See MIGRATIONS.md for rollback.


### Isolated runtime coverage

CI checks the generated origin policy using the pinned Cloudflared binary inside the actual Alpine app image, and exercises the HTTPS authentication proxy, incremental response streaming and WebSocket upgrade/data/reconnection with disposable certificates. It never uses an external tunnel, production credentials or origins. Actual Cloudflare edge reconnect and end-to-end TLS trust still require the operator's real-instance acceptance.
