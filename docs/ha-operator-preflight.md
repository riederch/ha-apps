# Betreiber-Preflight für HA-App-Updates

Die [CLI-Inventur](../scripts/ha-operator-preflight.sh) sammelt ausschließlich lesend die für die ersten Abnahmeschritte erforderlichen HA-Core-/App-Versionsstände und abstrahierte Cloudflared-Origin-Einstellungen. Sie startet keine Apps neu, ändert keine Konfiguration, erstellt keine Backups und überträgt keine Daten. Voraussetzung: Terminal mit bereits berechtigter HA-CLI und jq.

## Ausführen

Datei aus dem geprüften Repository-Commit lokal speichern, vor der Ausführung prüfen und im HA-Terminal aufrufen:

```sh
sh ha-operator-preflight.sh
```

Die JSON-Ausgabe kann nach persönlicher Kontrolle intern zur Abnahme weitergegeben werden. Keine ungefilterten `ha apps info`-Ausgaben, Logs, Token oder vollständigen Konfigurationsdateien teilen. Die Inventur verwendet `ha apps`/`ha apps info` mit Rückfall auf die ältere Bezeichnung `addons` sowie `ha core info`, jeweils mit `--raw-json --no-progress`. Die Supervisor-API liefert die App-Liste weiterhin unter `data.addons`.

## Auswertung und Grenzen

- `apps`: installierte und angebotene Versionen zu den fünf bekannten App-Slugs (einschließlich gleichnamiger Apps aus anderen Quellen, sofern vorhanden). Die Quelle vor einer Freigabe zusätzlich prüfen.
- `core`: installierte Core-Version und SSL-Flag; dieses Flag allein beweist nicht das tatsächliche Cloudflared-Origin-Protokoll.
- `cloudflared`: lokal/remote, routenweise Protokoll und Authentifizierungstyp, Vorhandensein optionaler TLS-Parameter, Catch-all- und HA-Routenstatus. Die Ausgabe enthält keine Zugangsdaten, Hostnamen, IP-Adressen, URL-Pfade oder CA-Dateinamen.
- `status: unavailable`, fehlende App-Einträge oder `scheme: other` sind offene Befunde, keine Freigabe. Supervisor kann bei fehlender Berechtigung die Optionen einer anderen App als leeres Objekt `{}` zurückgeben. Die Inventur wertet dies ausdrücklich als nicht verfügbar aus, nicht als lokalen Tunnel oder fehlende Authentifizierung. Keine Schutzoptionen deaktivieren und keine Token-Rechte erweitern, nur um die Inventur zu ermöglichen. In diesem Fall die abstrahierte Konfiguration direkt in der HA-App-Oberfläche prüfen. Die Inventur ist nicht in der produktiven Installation getestet.
- Bei HTTPS-Origin separat Zertifikatskette, tatsächlichen Zielnamen, Vertrauen und Erreichbarkeit vor Ort prüfen. Bei remote verwaltetem Tunnel ist die Cloudflare-Konfiguration maßgeblich; die lokale Zusammenfassung ersetzt diese nicht.
- Gitea: tatsächlichen Datenbanktyp, externe Datenpfade, Backup und nachgewiesenen isolierten Restore zusätzlich belegen. Keine Backup-Dateien oder app.ini mit Geheimnissen übermitteln.
- Local EMS: als Integration nicht in der App-Liste enthalten. Installierte/angebotene Version, Repository-Quelle und Erhalt von Config-Entry, Entitäten und Historie separat prüfen.
- Runner: vollständige Branch-/Runner-Zuweisungsinventur, Checkout-Kompatibilität und Testläufe bleiben eigenständige Abnahmekriterien.

Eine grüne Repository-CI oder eine erfolgreiche CLI-Inventur ist keine produktive Migrationsfreigabe. Siehe [Migrationsplan](gitea-28-migration-plan.md) und [Release Gates](ha-app-release-gates.md).

## Tests

```sh
python3 -m unittest discover -s scripts/tests -p test_ha_operator_preflight.py -v
```

Die synthetischen CLI-Fixtures prüfen moderne und ältere Kommandonamen, lokale und remote verwaltete Tunnel, ausgeblendete Zugangsdaten und Adressen, fehlerhafte Detailantworten, durch Supervisor redigierte Optionen, vollständig sichtbare lokale Standardoptionen und fehlgeschlagene App-Listen. Das bestehende Release Gate führt die Python-Tests automatisch aus.

Upstream-Referenzen: [HA CLI 6.1.1 – App-Liste](https://github.com/home-assistant/cli/blob/6.1.1/cmd/apps.go), [App-Details](https://github.com/home-assistant/cli/blob/6.1.1/cmd/apps_info.go), [Supervisor API](https://developers.home-assistant.io/docs/api/supervisor/endpoints/), [Supervisor 2026.12.3 – Berechtigungsprüfung für App-Optionen](https://github.com/home-assistant/supervisor/blob/2026.12.3/supervisor/api/apps.py).
