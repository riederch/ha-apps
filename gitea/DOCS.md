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


## 2026-12-09 – Gitea `1.27.2` → `1.27.3` (optional interim security patch)

- Same 1.27 release line, correcting Actions authorization, API token scopes and other security issues. Upstream AlexBelgium manifest at commit `1110d02d22e134d97a8b3f34849601e7cefadf0a` pins 1.27.3. No new privileges, options, or data mappings.
- This is an interim candidate if the Gitea 28.4.0 migration in #51 is delayed, **not** a substitute for that migration or for its later security fixes. Do not merge both candidates independently; if this patch is merged, rebase #51 on the actual deployed source version and repeat acceptance.
- Require the release gate and exact upstream image checks for AMD64 and ARM64, independent review, a consistent backup (including external DB/storage if present), and a tested restore before installation. Verify login, SSH/HTTPS clone and push, API/MCP and a trusted existing Actions workflow. No automatic deployment.
- Rollback: stop Gitea and restore the matching pre-upgrade data/configuration/database with image 1.27.2. Do not downgrade against potentially migrated data. Keep the 28-series configuration and retention decisions separate.

Sources: https://blog.gitea.com/release-of-1.27.3/ and https://github.com/alexbelgium/hassio-addons/commit/1110d02d22e134d97a8b3f34849601e7cefadf0a


### Synthetischer Migrations- und Restore-Test (CI)

Der AMD64-Job in `.github/workflows/gitea-image.yaml` prüft die tatsächlichen HA-Image-Binaries 1.27.2 und 1.27.3. Er legt ausschließlich temporäre SQLite-Testdaten mit Benutzer, privatem Repository und Issue an und vergleicht API-Daten, Git-Objekte und Datenbankintegrität vor/nach Upgrade und nach Rücksicherung eines getrennten Snapshots. Die Container haben keinen externen Netzwerkzugriff, keine veröffentlichten Ports und keinen Supervisor-Zugriff. Das ist kein Test des HA/S6-Startwrappers, der ARM64-Runtime, externer Datenbanken oder der tatsächlichen Installation. Produktiver Backup-/Restore-Nachweis und Freigabe bleiben erforderlich.
