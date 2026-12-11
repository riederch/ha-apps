# Migrationen

## 2026-12-09 – Gitea `1.27.2` → `1.27.3` (optional interim security patch)

- Same 1.27 release line, correcting Actions authorization, API token scopes and other security issues. Upstream AlexBelgium manifest at commit `1110d02d22e134d97a8b3f34849601e7cefadf0a` pins 1.27.3. No new privileges, options, or data mappings.
- This is an interim candidate if the Gitea 28.4.0 migration in #51 is delayed, **not** a substitute for that migration or for its later security fixes. Do not merge both candidates independently; if this patch is merged, rebase #51 on the actual deployed source version and repeat acceptance.
- Require the release gate and exact upstream image checks for AMD64 and ARM64, independent review, a consistent backup (including external DB/storage if present), and a tested restore before installation. Verify login, SSH/HTTPS clone and push, API/MCP and a trusted existing Actions workflow. No automatic deployment.
- Rollback: stop Gitea and restore the matching pre-upgrade data/configuration/database with image 1.27.2. Do not downgrade against potentially migrated data. Keep the 28-series configuration and retention decisions separate.

Sources: https://blog.gitea.com/release-of-1.27.3/ and https://github.com/alexbelgium/hassio-addons/commit/1110d02d22e134d97a8b3f34849601e7cefadf0a


## 2026-12-10 – Gitea Runner `5.4.1-rch1` → `5.4.1-rch2` (Node.js bridge)

- Retain the 5.4.1 runtime and built-in checkout; add Alpine Node.js 24 for pinned checkout v5.1.0. No new HA permissions or persistent state changes.
- Back up app options and registration; finish running jobs before restart. Verify both old built-in and new pinned checkout on the actual ARM64 runner, token handling, and registration continuity.
- Migrate assigned workflows only after the bridge is accepted; verify both read-only and intentionally writing jobs. Runner 6.2.0 remains a separate candidate until migration is complete.
- Rollback: reinstall 5.4.1-rch1 with matching data and previous compatible workflows. No automatic deployment.

## 2026-12-09 – Cloudflared Origin Auth `7.0.21-rch2` → `7.0.23-rch1`

- Base app `7.0.23` includes cloudflared `2026.11.2`; upstream prepare script content matches v7.0.21. Preserve local fail-closed guards, credential redaction, app options, protected loopback routes and persistent tunnel files.
- Require both architecture builds, prepare-import and auth regression tests. Back up before installation; verify 401 for missing/invalid Basic and Bearer credentials, valid access, unprotected access, tunnel reconnect and rejection of remote tunnel with local auth. Origin TLS verification (#41) remains unchanged.
- Rollback: stop app, restore `7.0.21-rch2` and matching app data; verify protected ingress before reconnecting clients.

Source: https://github.com/homeassistant-apps/app-cloudflared/releases/tag/v7.0.23

## 2026-11-11 – Vaultwarden `0.29.1` → `0.29.2` / Server `1.37.4` → `1.37.5`

- **Security:** Upstream Vaultwarden 1.37.5 fixes website-icon and emergency-access issues (advisories GHSA-x9cq-f669-vrr4, GHSA-9pjj-f9g5-3x4c).
- **Back up before rollout:** Create and verify a full Home Assistant app backup, including `/data`, attachments and configuration. For external PostgreSQL/MariaDB, take a separate database-server backup.
- **SQLite rollback point:** The startup wrapper creates `/data/migration-backups/db.sqlite3.pre-1.37.5` before server startup and checks source and snapshot with `PRAGMA quick_check`. Existing older snapshots remain untouched; an existing 1.37.5 snapshot is verified before reuse.
- **Compatibility:** New web-vault support and stricter configuration validation may reject malformed numeric limits and purge schedule values. Inspect custom Vaultwarden settings if startup fails. Test web login, mobile clients, 2FA, organizations, attachments and emergency access.
- **Release process:** Publish the new multi-architecture image, confirm the Home Assistant app catalog offers `0.29.2`, then perform the upgrade on the target installation.

**Rollback:** Stop the app, restore the matching database snapshot and (if required) app data from the full backup, then run the previous app image. Do not start 1.37.4 on a database migrated by 1.37.5 without restoring the backup first.



## 2026-12-09 – Gitea MCP `1.11.0-rch1` → `1.13.0-rch1`

- Candidate pin `docker.gitea.com/gitea-mcp-server:1.13.0`; official Docker Hub lists AMD64 and ARM64, exact existing registry tag must pass both CI builds. No unpinned fallback.
- Keep wrapper, bridge, structured file reads, binary upload, read-only and bearer forwarding; no local database migration.
- Require CLI/build checks and bridge regressions. Operator: reconnect clients, check `tools/list`, file chunks, invalid bearer, read-only and controlled binary upload with SHA-256.
- Rollback: reinstall `1.11.0-rch1` and reconnect clients.

Source: https://hub.docker.com/r/gitea/gitea-mcp-server/tags

## 2026-11-11 – Gitea MCP `1.8.0-rch3` → `1.11.0-rch1`

- Pinnt die offizielle Container-Binärquelle `docker.gitea.com/gitea-mcp-server:1.11.0`, kein `latest`-Tag. Die Veröffentlichung des höheren Go-Modulstands alleine bestätigt kein verfügbares passendes Container-Image.
- Die vorhandene HTTP-Bridge, per-Request-Bearer-Weiterleitung, `read_only`-Filterung und Binär-Upload-Tools bleiben vorerst unverändert. Es werden keine Gitea- oder HA-Repositories migriert.
- Port `8080/mcp`, lokaler Backend-Port `8081`, bisherige App-Optionen und Token-Verwendung bleiben erhalten. Nach dem Neustart Toolschemas und MCP-Verbindung des Clients neu laden.
- Ein Docker-Build kann keine Protokollinkompatibilität beweisen oder ausschliessen. Auf einer Testinstallation `tools/list`, `get_file_contents` in Chunks, Fehlerfall bei ungültigem Token, schreibgeschützten Modus und einen kontrollierten Binär-Upload gegen ein Test-Repository prüfen.

**Rollback:** App `1.8.0-rch3` erneut installieren und MCP-Clients neu verbinden. Eine lokale Datenmigration der MCP-App ist nicht nötig.



## 2026-11-11 – Gitea Runner `5.0.0-rch3` → `5.4.1-rch1`

- Official upstream runtime: `docker.io/gitea/runner:5.4.1` for `amd64` and `aarch64`. The supported CLI flags `register --token-file`, `--no-interactive` and `daemon --labels` remain documented in the runner 5.x series.
- Local launch, `clean-env.sh` allowlist and unprivileged host-mode execution remain unchanged. No Docker socket, supervisor permission or privileged capabilities are added.
- Existing `/data/.runner`, `/data/.ha-runner-instance`, runner name, labels and app options are preserved. The runner should not require a fresh registration.
- Before the upgrade, finish current jobs and back up Home Assistant app state. Verify the runner reconnects, retains the `ha-runner:host` label, and can run a trusted `builtin:checkout` test job. Verify that Supervisor tokens are not inherited into jobs.
- CI image builds and shell tests are necessary but not sufficient to validate live job execution.

**Rollback:** Stop the updated app and use `5.0.0-rch3` with the original persistent registration. Avoid rollback while jobs are executing.



## 2026-11-11 – Cloudflared Origin Auth `7.0.19-rch1` → `7.0.21-rch1`

- Base image: `ghcr.io/homeassistant-apps/cloudflared/{arch}:7.0.21`, packaging cloudflared `2026.10.7`.
- The upstream `prepare/run.sh` has the same Git blob SHA in 7.0.19 and 7.0.21; the original entrypoint guard and our import/redaction mechanism are unchanged.
- All local Basic/Bearer authentication option keys, protected-host processing, tunnel credential paths, and port bindings remain unchanged. `/data/cert.pem` and `/data/tunnel.json` are not migrated.
- Create a Home Assistant app backup before upgrade. After the update, verify a protected Basic and Bearer route each return HTTP 401 without credentials, allow valid credentials, and that an unprotected route and tunnel reconnect still function.
- Known inherited limitations remain: HTTPS origin certificate verification is disabled in the existing Nginx overlay and in the upstream Cloudflared ingress configuration. Remotely managed tunnels selected with `tunnel_token` do not use local ingress authentication settings. Handle security hardening in a separately validated change.

**Rollback:** Stop the app and use the prior app image with unchanged `/data`. Test the reconnect and local authorization routes again; review any externally changed Cloudflare tunnel configuration separately.


## 2026-11-02 – Gitea Runner `5.0.0-rch2` → `5.0.0-rch3`

- Vor dem Runner-Start entfernt ein `env -i`-Entrypoint alle geerbten Home-Assistant-Umgebungsvariablen mit Ausnahme einer Positivliste (`PATH`, `HOME`, `TZ`); auch `SUPERVISOR_TOKEN` / `HASSIO_TOKEN` gelangen dadurch nicht mehr per Environment in Host-Mode-Jobs.
- Runtime-Konfiguration, `/data/.runner`, Registrierung, Runner-Name und Labels bleiben erhalten. Keine Neuregistrierung erforderlich.
- Die App muss aktualisiert und **neu gestartet** werden, um die Schutzmaßnahme wirksam zu machen.
- Bereits vor der Aktualisierung offengelegte Tokens und Logs bleiben ein getrennter Sicherheitsvorfall; Zugangsdaten widerrufen/rotieren und Log-Berechtigungen prüfen.
- Host-Mode bleibt eine Vertrauensgrenze: absichtlich bösartige Workflows und CI-Secrets aus anderer Quelle können nicht generell durch diese Bereinigung unterbunden werden.
- Rollback auf `5.0.0-rch2` möglich, aber wegen erneut geerbter HA-Tokens nicht empfohlen.


## 2026-10-22 – Security and compatibility update

### Vaultwarden `0.29.0` → `0.29.1` / Server `1.37.2` → `1.37.4`

- Security release 1.37.4 addresses organization revocation, 2FA, invitations, attachments and other vulnerabilities; see upstream release notes.
- The Debian base moves to `9.5.0`; s6 user-service declarations move to `/etc/s6-overlay/user-bundles.d/user/contents.d` per upstream.
- App data stays under `/data`. On first start with SQLite, a verified one-time snapshot is created at `/data/migration-backups/db.sqlite3.pre-1.37.4` before server startup. Existing `pre-1.37.2` backups are preserved.
- For external PostgreSQL/MariaDB databases, create a database-server backup before upgrading.
- Reverse proxy operators: when `IP_HEADER=X-Forwarded-For`, check `IP_HEADER_TRUSTED_PROXIES`; changed trusted-proxy address selection can affect rate limiting and logging.

**Rollback:** Stop the app, restore the matching pre-upgrade database snapshot when the server has already applied schema changes, then use the previous app image. Do not start an older server against a newer migrated database.

### Cloudflared Origin Auth `7.0.14-rch1` → `7.0.19-rch1`

- Upstream HA app base 7.0.19 includes cloudflared `2026.10.3` and its eMudhra certificate-trust security fix. No separate binary download is required.
- Fixes an incorrect attempt to strip the guarded `main` call while sourcing the upstream prepare script, which could leave an empty Bash `if` block. The import now checks the upstream guard and uses `source` safely.
- Local tunnel credential paths `/data/cert.pem` and `/data/tunnel.json`, app options and protected-host authentication remain unchanged.
- After updating, explicitly test protected Basic/Bearer hosts (401 without credentials, normal access with credentials), unprotected hosts, and tunnel reconnects.

**Rollback:** Previous `7.0.14-rch1` app version, preserving /data. Due to the certificate-trust fix, avoid rolling back cloudflared to a vulnerable binary.

### Gitea MCP `1.7.0-rch1` → `1.8.0-rch1`

- Official upstream MCP binary 1.8.0; unchanged local options, TCP port 8080, endpoint `/mcp` and per-request Bearer token forwarding.
- The app is stateless. Reconnect clients to refresh the advertised MCP tools; validate actual Gitea operations before relying on them.

**Rollback:** Previous `1.7.0-rch1` image, no data migration.

### Unchanged components

- **Gitea** remains at `1.27.2`: current upstream HA image tracks the 28.x release line, requiring a separate server/database migration review and verified backup before enabling an update.
- **Gitea Runner** stays at `5.0.0-rch2`, already on the current 5.0.0 release.

## 2026-10-09

### Gitea Runner `5.0.0-rch1` → `5.0.0-rch2`

- Die persistente Runner-Registrierung unter `/data/.runner` bleibt unverändert.
- Runner-Name, Labels und Gitea-Instanzkonfiguration bleiben unverändert.
- Das App-Image enthält zusätzlich Python 3 für deterministische Knowledge-Base-Tools und deren Tests.
- Docker-Socket, Supervisor-Zugriff und privilegierte Rechte bleiben weiterhin deaktiviert.

Ein Rollback auf `5.0.0-rch1` benötigt keine Datenmigration.

Dieses Dokument beschreibt zustandsbehaftete Updates und die dafür vorgesehenen Rollback-Punkte. Ziel ist, bestehende Home-Assistant-App-Installationen ohne Neuinstallation oder Verlust der App-Konfiguration weiterzuführen.

## 2026-09-02

### Vaultwarden `0.28.1` → `0.29.0` / Server `1.37.1` → `1.37.2`

- Der persistente Datenpfad bleibt `/data`.
- `config.json`, Anhänge und sonstige Vaultwarden-Daten werden nicht verschoben oder neu angelegt.
- Wenn die Standard-SQLite-Datenbank `/data/db.sqlite3` existiert, erstellt die App **vor dem ersten Start von 1.37.2** einmalig eine konsistente SQLite-Sicherung unter `/data/migration-backups/db.sqlite3.pre-1.37.2`.
- Vor und nach der Sicherung wird `PRAGMA quick_check` ausgeführt. Bei einem Fehler wird der Start abgebrochen, bevor Vaultwarden die Datenbank öffnen und interne Schema-Migrationen anwenden kann.
- Vaultwarden selbst führt notwendige Datenbank-Schema-Migrationen beim Serverstart aus.
- Bei PostgreSQL oder MariaDB liegt die Datenbank außerhalb des App-Containers. Die App verändert die Verbindungsparameter nicht und kann dafür keinen lokalen Datenbank-Snapshot erstellen. Vor dem Upgrade sollte deshalb zusätzlich ein Backup des externen DB-Servers vorhanden sein.

**Rollback:** App stoppen, bei SQLite die gesicherte Datei als `/data/db.sqlite3` wiederherstellen und anschließend die vorherige App-Version starten. Ein Downgrade sollte nicht gegen eine bereits von einer neueren Vaultwarden-Version migrierte Datenbank erfolgen.

### Gitea MCP `1.6.0-rch1` → `1.7.0-rch1`

- Die App ist zustandslos; es gibt keine lokale Datenbank oder persistente MCP-Konfiguration zu migrieren.
- Die bestehenden Optionen `gitea_host`, `insecure`, `read_only` und `debug` bleiben unverändert.
- Der Endpunkt bleibt `/mcp` auf Port `8080`.
- Bearer-Token-Passthrough bleibt unverändert; Tokens werden weiterhin pro Request vom Client geliefert und nicht in der App gespeichert.
- Gitea MCP 1.7.0 erweitert bzw. konsolidiert die angebotenen Tools und unterstützt neuere MCP-Protokollstände. MCP-Clients sollten nach dem Upgrade die Verbindung einmal neu aufbauen bzw. die Tool-Liste neu laden.

Ein Rollback auf `1.6.0-rch1` benötigt keine Datenmigration.

### Cloudflared Origin Auth `7.0.13-rch6` → `7.0.14-rch1`

- Die Upstream-App-Basis wechselt von `7.0.13` auf `7.0.14`.
- Die Cloudflared-Binärdatei wechselt von `2026.8.2` auf `2026.8.3`.
- Persistente Tunnel-Daten bleiben unverändert in `/data`, insbesondere `cert.pem` und `tunnel.json`.
- Alle bestehenden Optionen für `external_hostname`, `additional_hosts`, Tunnel-Konfiguration sowie Basic-/Bearer-Schutz bleiben schema-kompatibel.
- Der Overlay-Code übernimmt weiterhin die Upstream-Funktionen und ergänzt ausschließlich die lokale Authentifizierungsschicht. Die 7.0.14-Upstream-Initialisierung unterstützt die aktuelle Home-Assistant-HTTP-Storage-Struktur; dafür ist keine manuelle Anpassung an bestehenden Tunnel-Daten erforderlich.

Ein Rollback auf `7.0.13-rch6` benötigt keine Datenkonvertierung, solange Tunnel-Zertifikat und Credentials nicht manuell ersetzt wurden.

### Gitea

Gitea bleibt vorerst auf `1.27.2`, weil das verwendete Home-Assistant-Runtime-Image von `alexbelgium/hassio-addons` noch auf diesem Stand liegt. Deshalb findet in diesem Update keine Gitea-Datenbankmigration statt.
