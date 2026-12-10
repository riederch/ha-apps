# Local EMS — eigenständiges Marketplace-Repository

Stand 10.12.2026. Kandidat aus ha-apps `dfb18e7c8a487aa0b668a44e7c5d7cfec3cd244e` (0.5.0b9). Vorheriger 0.5.0b8-Auslagerungskandidat: `fe5b530e06e645a613297f6cc6cb4a01e1792743`. Geplanter Zielname: `riederch/local-ems`. Der Zielname ist eine Arbeitsentscheidung, noch kein existierendes oder freigegebenes Repository. Das bisherige gemischte Repository bleibt der führende Entwicklungsstand, bis der Quellenwechsel ausdrücklich abgeschlossen ist.

## Grund

Home Assistant 2026.11 führt Marketplace statt HACS ein. Marketplace lehnt HA-OS-App-Repositories ab. Quelle: https://contributors.home-assistant.io/marketplace/reference/repository-structure/ und https://www.home-assistant.io/integrations/marketplace . Die eigenständige Quelle benötigt `custom_components/local_ems/`, `hacs.json`, Manifest mit Version, Dokumentation und Issue-Tracker, Lizenz und Brand-Assets.

## Veröffentlichung (noch nicht ausgeführt)

1. Neues öffentliches GitHub-Repository `riederch/local-ems` anlegen; Beschreibung: Local, vendor-neutral Home Energy Management System for Home Assistant; Topics: home-assistant, hacs, energy-management, ems. GitHub-Connector kann derzeit kein Repository anlegen.
2. Nach bestandener CI den **exakten geprüften Export-Commit** als Git-Archiv exportieren. Nur den Arbeitsbaum der Auslagerung verwenden, nicht die gemischte Git-Historie pushen. Historische Nachweise sind über den verlinkten unveränderlichen Quellcommit und das ursprüngliche Repository zugänglich. Beispiel in einem sauberen Arbeitsverzeichnis:

```sh
git clone --branch maintenance/local-ems-marketplace-split-20261210 --single-branch https://github.com/riederch/ha-apps.git local-ems-source
cd local-ems-source
git rev-parse HEAD
# Compare with the accepted CI commit before exporting.
mkdir ../local-ems-export
git archive HEAD | tar -x -C ../local-ems-export
cd ../local-ems-export
git init -b main
git add .
git commit -m 'Import Local EMS standalone candidate from verified ha-apps snapshot'
git remote add origin https://github.com/riederch/local-ems.git
git push -u origin main
```

3. Im neuen Repository vollständige CI einschließlich HACS/Marketplace-Metadaten ohne Ausnahmen bestehen lassen; keine Freigabe allein aufgrund der Exportstruktur. Vor Versions-/Tag-Veröffentlichung Manifestversion und Release-Tag abgleichen; Beta nicht als stabile Version kennzeichnen. Falls der Quellstand inzwischen weiterentwickelt wurde, Export aktualisieren und Tests wiederholen. Keine parallelen divergierenden Entwicklungslinien.

## Abnahme auf isoliert wiederhergestellter HA-Instanz

- Vollständige konsistente HA-Sicherung erstellen, einschließlich Recorder und `custom_components`; externe Datenbank separat sichern. Wiederherstellung isoliert nachweisen; keine realen Aktoren, produktiven Webhooks oder Cloud-Verbindungen freigeben.
- Vorher: Config-Entry-ID, Domain `local_ems`, alle Entity-IDs und Unique-IDs, Optionen, Quellsensor, Monatsaggregat samt Abdeckung, Recorder-Historie und Dashboard-Konfiguration erfassen. Nur Testdaten in CI.
- Neue Quelle über Marketplace hinzufügen. Den Vorgang für den Repository-Wechsel auf dem Klon erproben; nicht die Integration aus Geräte & Dienste entfernen, keinen zweiten Config-Entry anlegen, keine manuellen Änderungen an `.storage`. Falls die UI den Quellenwechsel nicht ohne Dateilöschung/Config-Entry-Verlust anbietet, nicht improvisieren; vorerst alten Stand behalten und den sicheren Datei-/Katalogwechsel auf der Testinstanz klären. Die CI prüft sowohl 0.5.0b8 → 0.5.0b9 als auch einen Quellenwechsel 0.5.0b9 → 0.5.0b9 bei gestopptem Core; der neue optionale Sensor bleibt bei Altbeständen zunächst deaktiviert. Die Marketplace-Metadatenmigration und echte Produktionsdaten sind nicht Bestandteil dieser Testsimulation.
- Exakt einen Integrationsordner verwenden. Bei gestopptem HA den verifizierten Integrationsbaum atomar ersetzen (alte Dateien separat sichern, nicht in `custom_components` belassen); Config-Entry und Recorder unverändert. HA starten; Domain, Registry, Historie, Optionen, Monatswert und `/local_ems/` Frontend-Ressourcen prüfen. Bestehende Karten `custom:local-ems-flow-card` und `custom:local-ems-peak-gauge-card` prüfen; neuer Katalog-Eintrag muss den gleichen Ordner aktualisieren.
- Neue Marketplace-Quelle muss Update- und Rollback-Pfad nachweisbar beherrschen. Bei Fehler altes vollständiges Backup restaurieren; alte Version und ursprüngliche Repo-Verknüpfung wiederherstellen. Nicht löschen oder neu einrichten, solange Identität und Historie nicht erhalten sind.
- Erst nach erfolgreicher isolierter und produktiver Abnahme, Nutzerfreigabe und Dokumentation den alten Integrationscode/hacs.json aus `ha-apps` in eigenem PR entfernen. HA-OS-Apps nicht ändern.

## Abgrenzung

Keine Steuerungsaktivierung, kein Rebranding der Domain, keine Änderung von Entity-IDs, keine Migration von Benutzer-Daten außerhalb der isolierten Testinstanz. GitHub-Katalogmetadaten und produktive Marketplace-Migration bleiben bis zur tatsächlichen Prüfung offen.
