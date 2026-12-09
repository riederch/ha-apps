# Gitea

Diese App stellt einen vollständigen Gitea-Server unter Home Assistant OS bereit.

## Installation

1. App installieren.
2. Standardmäßig werden die Ports `3000` für die Weboberfläche und `2222` für Git über SSH verwendet.
3. App starten.
4. Die Weboberfläche öffnen und den Gitea-Einrichtungsassistenten abschließen.
5. Die App danach einmal neu starten.

## Standardkonfiguration

```yaml
ssl: false
certfile: fullchain.pem
keyfile: privkey.pem
APP_NAME: Gitea for Home Assistant
DOMAIN: homeassistant.local
ROOT_URL: ""
env_vars: []
```

Wird `ROOT_URL` leer gelassen, ermittelt die zugrunde liegende App die URL aus Protokoll, Domain und veröffentlichtem Port.

## Daten und Sicherung

Die Gitea-Daten sind Bestandteil der Home-Assistant-App-Daten und müssen in vollständige Home-Assistant-Backups aufgenommen werden. Wichtige Repositories sollten zusätzlich auf ein zweites System gespiegelt werden.

Die Gitea-Konfiguration `app.ini` wird durch die zugrunde liegende App im App-Konfigurationsverzeichnis bereitgestellt.

## Herkunft

Diese Definition verwendet das von AlexBelgium gepflegte Gitea-App-Image. Dadurch kann die App ausschließlich über dieses Repository installiert werden, während Build- und Laufzeitpflege weiterhin vom etablierten Upstream-Projekt stammen.


## 2026-12-09 – Gitea `1.27.2` → `28.4.0` (Draft, deployment blocked)

- Security maintenance release; upstream AlexBelgium manifest lists `28.4.0`. No widened privileges or schema changes in the wrapper.
- Preflight, real installation configuration, image architecture/pull verification, consistent backup including external data, isolated restore and acceptance are mandatory before merge or rollout; see `docs/gitea-28-migration-plan.md`. These are not verified yet.
- Verify ROOT_URL, Egress, Actions retention, login, SSH/HTTPS clone and push, API/MCP, runner and workflow compatibility. On failure restore matching pre-upgrade data, config and DB together before restarting 1.27.2.

Sources: https://blog.gitea.com/release-of-28.4.0/ and https://github.com/alexbelgium/hassio-addons/tree/master/gitea
