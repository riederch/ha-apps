# Home Assistant Apps

Eigenes Home-Assistant-Repository von Christoph Rieder mit fünf Home-Assistant-OS-Apps. Die weitere Entwicklung der benutzerdefinierten Integration **Local EMS** erfolgt ausschließlich im [eigenständigen Repository](https://github.com/riederch/ha-local-ems). Die bisherige Integrationskopie bleibt hier vorübergehend als Kompatibilitäts- und Rückfallstand erhalten. Apps und Integration haben unabhängige Versionsstände und Installationswege.

## Enthaltene Apps

| App | Zweck |
|---|---|
| [**Gitea**](gitea/README.md) | Selbst gehosteter Git-Dienst mit Repositories, Issues, Pull Requests, SSH und Actions |
| [**Gitea MCP**](gitea_mcp/README.md) | MCP über Streamable HTTP mit strukturiertem Dateizugriff, Binär-Uploads und optionalem Read-only-Modus |
| [**Gitea Runner**](gitea_runner/README.md) | Vertrauenswürdige Host-Mode-Actions mit Git, Python und Node.js; aktuelle Zwischenversion unterstützt beide Checkout-Verfahren |
| [**Vaultwarden**](vaultwarden/README.md) | Selbst gehosteter, Bitwarden-kompatibler Passwortmanager |
| [**Cloudflared Origin Auth**](cloudflared_auth/README.md) | Cloudflare Tunnel mit optionalem Basic-/Bearer-Zugriffsschutz für lokal verwaltete Zusatzhosts |

Jede App besitzt eine eigene Store-Einführung und ein eigenes Icon und Logo.
Die Integration [Local EMS](https://github.com/riederch/ha-local-ems) hat eigene lokale Markenbilder und eine deutsch-/englischsprachige Einrichtung. Der [historische Integrationsstand](#local-ems-benutzerdefinierte-integration-beta-050b9) in diesem Repository ist während der Migration weiterhin dokumentiert.
[Branding-Übersicht, Herkunft und Validierung](docs/branding.md).

## Repository in Home Assistant hinzufügen

1. **Einstellungen → Apps → App-Store** öffnen.
2. Rechts oben **⋮ → Repositories** wählen.
3. Folgende URL hinzufügen:

   ```text
   https://github.com/riederch/ha-apps
   ```

4. Den App-Store aktualisieren.
5. Danach die gewünschten Apps aus diesem Repository installieren.

## Sicherheit

Für Gitea MCP wird ein Gitea-Zugriffstoken nicht dauerhaft in der App gespeichert. Im HTTP-Modus sendet der jeweilige MCP-Client den Token als Bearer-Token. Für reine Wissensabfragen kann die MCP-App zusätzlich mit `read_only: true` gestartet werden.

Der Gitea Runner läuft standardmäßig im Host-Mode innerhalb seines eigenen Home-Assistant-App-Containers und erhält weder Docker-Socket noch privilegierte Host-Rechte. Er ist für vertrauenswürdige, leichte Workflows mit dem dedizierten Label `ha-runner` gedacht.

Vaultwarden generiert beim ersten Start einen temporären Admin-Token und zeigt ihn im App-Log an. Dieser sollte unmittelbar im Vaultwarden-Adminbereich gespeichert oder ersetzt werden.

Cloudflared Origin Auth verwendet für geschützte Zusatzhosts einen ausschließlich auf `127.0.0.1` gebundenen Nginx-Proxy im App-Container. Dieser prüft eingehende Basic- oder Bearer-Zugangsdaten, bevor der Request zum internen Origin-Dienst weitergeleitet wird. Die Zugangsdaten werden nicht an den Origin weitergereicht und nicht in die erzeugte Cloudflared-Ingress-Konfiguration geschrieben.

## Migrationen

Bestehende Installationen werden bei Versionswechseln nach Möglichkeit ohne manuelle Neukonfiguration übernommen. Versionsspezifische Hinweise, Rollback-Punkte und unveränderte Datenpfade sind in [`MIGRATIONS.md`](MIGRATIONS.md) dokumentiert.
Für die produktive Abnahme steht eine [rein lesende Betreiber-Inventur](docs/ha-operator-preflight.md) zur Verfügung.

## Aktuelle Runtime-Stände

- Gitea: `1.27.2`
- Gitea MCP: `1.13.0`
- Gitea Runner: `5.4.1` (App `5.4.1-rch2`, bereinigte Job-Prozessumgebung und Node.js 24 als Migrationsbrücke)
- Vaultwarden: `1.37.5`
- Cloudflared: `2026.11.2`

## Herkunft

Die Gitea-App verwendet die etablierte Gitea-App aus [`alexbelgium/hassio-addons`](https://github.com/alexbelgium/hassio-addons/tree/master/gitea) als Runtime-Image.

Gitea MCP verwendet den offiziellen Gitea-MCP-Server `1.13.0` aus `docker.gitea.com/gitea-mcp-server`; lokaler Wrapper und HTTP-Bridge ergänzen Home-Assistant-Konfiguration, strukturierte Dateiausgaben und Binär-Uploads.

Gitea Runner verwendet den offiziellen Runner `5.4.1` aus `docker.io/gitea/runner`; der lokale Wrapper ergänzt Home-Assistant-Konfiguration, persistente Registrierung, eine bereinigte Umgebung und Node.js 24 für vertrauenswürdige Host-Mode-Workflows.

Die Vaultwarden-App basiert auf [`hassio-addons/app-vaultwarden`](https://github.com/hassio-addons/app-vaultwarden) und verwendet Vaultwarden `1.37.5`.

Cloudflared Origin Auth ist ein schlanker Overlay-Fork von [`homeassistant-apps/app-cloudflared`](https://github.com/homeassistant-apps/app-cloudflared), aktuell auf App-Basis `7.0.23` mit Cloudflared `2026.11.2`. Details zu den übernommenen Komponenten stehen in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## Local EMS (benutzerdefinierte Integration, Beta 0.5.0b9)

**Local EMS** ist ein lokales, herstellerunabhängiges Home Energy Management
System (HEMS) für Home Assistant. Es nutzt vorhandene HA-Entitäten und die
HA-Datenhaltung statt einer zweiten Verbrauchsdatenbank. Es dient der
Überwachung, Transparenz und Vorbereitung koordinierter Verbraucherregelung.
Aktuell arbeitet es gegenüber angeschlossenen Geräten ausschließlich lesend:
keine automatische Lastabschaltung, Ladestromregelung oder Netzschutzfunktion.

### Funktionsumfang

| Modul | Aktueller Stand |
|---|---|
| Viertelstunden-Peak-Monitor | Feste lokale 15-Minuten-Fenster, Netzbezugsenergie, Ist-Durchschnitt, gesicherte Untergrenze, Prognose, Leistungsbudget und Warnung |
| **Monatsspitze** (0.5.0b8) | Maximum abgeschlossener Netzbezugs-Viertelstunden, native kW-Entität, Monatswechsel, RestoreSensor und Recorder-Rekonstruktion |
| Wirtschaftliches Leistungsziel (0.5.0b9) | Optionale Empfehlung aus Basiswert und exakter beobachteter Monatsspitze, gekappt durch die feste Leistungsgrenze; keine Aktorik |
| Geräteverwaltung | Flexible Verbraucher und Wallboxen mit Leistungswerten, Prioritäten und Planungsgrenzen; HA-Config-Entry-Optionen |
| Netz-/EPS-Sicherheit | Herstellerneutrale Statusquellen, Smartmeter-Heartbeat, Betriebsmodus und Freigabe-/Lastabwurfsignale; keine physischen Schaltbefehle |
| Energiefluss | Eingebetteter Original-Power-Flow-Card-Plus-Renderer, Energy-Dashboard-/EMS-Quellen und normierte Vorzeichen |
| Peak-Gauge | Ist-Durchschnitt, separate Endprognose, Warn-/Grenzwerte, Restzeit und Datenqualität |

### Monatsspitze und leistungsabhängige Netzentgelte

Die Entität `sensor.local_ems_monthly_peak_demand` (tatsächliche Entity-ID
wird von HA vergeben) zeigt den höchsten bestätigten Viertelstundenwert
des laufenden **lokalen Kalendermonats** in kW:

`P_monat = max(4 × (E_ende - E_beginn))`, Energiezählerstände in kWh.

Nur abgeschlossene Viertelstunden zählen; Momentanleistung und Prognosen
gehen nicht ein. Der Höchstwert bleibt innerhalb des Monats erhalten.
Bei Neustarts wird er über HA wiederhergestellt und aus verfügbarer
Recorder-Historie ergänzt. Am Monatswechsel ist er zunächst unbekannt,
bis eine gültige neue Viertelstunde vorliegt. Zeitpunkt, Messqualität,
gültige/fehlende/ausstehende Intervalle und der verfügbare Vormonatswert
sind Attribute. Fehlende Historie wird als unvollständig ausgewiesen.
Der Sensor ist eine informative Messgröße, kein Nachweis der offiziellen
Netzabrechnung.

### Installation und Aktualisierung

**Neue Entwicklungsquelle:** [riederch/ha-local-ems](https://github.com/riederch/ha-local-ems). Der eigenständige Import von `0.5.0b9` (Commit [956d377](https://github.com/riederch/ha-local-ems/commit/956d377d0806fa7ca352380a6e2f0eda77fb895a)) hat [Standalone-Tests](https://github.com/riederch/ha-local-ems/actions/runs/48536560465) und [HACS/hassfest](https://github.com/riederch/ha-local-ems/actions/runs/48536560538) bestanden. Stand 11.12.2026 fehlt noch der veröffentlichte Beta-Release und der praktische Marketplace-Quellenwechsel ist nicht abgenommen.

**Bestehende Installationen:** Die alte Repository-Zuordnung und die Integrationsdateien vorerst behalten. Keine Deinstallation, keine zweite Config-Entry und keine manuelle Änderung an `.storage`. Der Marketplace ab HA 2026.11 akzeptiert keine gemischten HA-OS-App-Repositories. Neue Installationen und spätere Updates sollen nach der entsprechenden Release-/Migrationsfreigabe ausschließlich aus dem eigenständigen Repository erfolgen. Siehe [Migrationsanleitung](https://github.com/riederch/ha-local-ems/blob/main/docs/marketplace-migration.md), [Abnahmeticket](https://github.com/riederch/ha-local-ems/issues/1) und [ha-apps #39](https://github.com/riederch/ha-apps/issues/39).

Die folgenden Konfigurations- und Versionshinweise beschreiben den erhaltenen Integrationsstand. Ein kumulativer, ausschließlich Netzbezug messender Wh/kWh-Sensor ist erforderlich; weitere Geräte und Messquellen werden über die Integrationseinstellungen zugeordnet.

Bei einem Update bestehender Einträge sind für die neue Monatsspitze weder
eine Neukonfiguration noch zusätzliche YAML-Helfer nötig.

Optionale Dashboard-Karten über dieselbe JS-Ressource:

```yaml
type: custom:local-ems-flow-card
```

```yaml
type: custom:local-ems-peak-gauge-card
```

Bei manuell verwalteten Lovelace-Ressourcen die Cache-Version auf
`/local_ems/local-ems-flow-card.mjs?v=0.5.0b9` aktualisieren.

### Validierung und Betriebsgrenzen

Stand 10.12.2026: Version `0.5.0b8` ist über [PR #53](https://github.com/riederch/ha-apps/pull/53)
auf `main` gemergt. 65 Python- und 59 Frontend-Tests, ein isolierter
Laufzeittest mit Home Assistant Core 2026.12.1 und echtem SQLite-Recorder,
Hassfest/HACS (mit dokumentierten Katalog-Ausnahmen) sowie das Release-Gate
waren erfolgreich. Der Laufzeittest prüft die tatsächliche Entitätsanlage,
Rekonstruktion, Heartbeats, Datenlücken, Reload, Prozessneustart und
Monatswechsel mit künstlichen Zählerdaten.

**Offen:** Abnahme in der tatsächlichen HA-Installation und Vergleich mit
offiziellen Viertelstundenwerten von Kärnten Netz. Die Beta ist kein
zugelassener Netzleistungsbegrenzer; aktive Gerätesteuerung bleibt Zukunftsarbeit.
Der öffentliche HACS-Katalog ist nicht freigegeben.

Weiterführende Dokumentation:
[Architektur und Monatsspitze](docs/local-ems.md),
[Geräteverwaltung und Sicherheit](docs/local-ems-devices.md),
[Energiefluss](docs/local-ems-flow.md),
[Peak-Gauge](docs/local-ems-peak-gauge.md).

Die folgenden Versionsnotizen dokumentieren die bisherige Entwicklung der Integration;
sie sind keine separate aktuelle Versionsbeschreibung. Aktuelle Dokumentation, neue Änderungen und Issues gehören in das eigenständige Repository.

### Local EMS 0.1.0b2 – Anzeige als Integration

Die erste Beta `0.1.0b1` wurde im Manifest versehentlich als
`integration_type: helper` eingestuft. Home Assistant zeigt solche
Config-Entries im Bereich **Helfer** statt als eigenständige Integration.
Version `0.1.0b2` verwendet `integration_type: hub`: Das Local EMS
erscheint nach HACS-Update und Neustart bei **Einstellungen →
Geräte & Dienste → Integrationen**. Eine bestehende Konfiguration und
die Entitäts-IDs werden dabei nicht geändert; vor einer etwaigen
Neuinstallation bitte zuerst Logeinträge zu `local_ems` prüfen.

## Lizenzen

**Eigener Quellcode** dieses Repositories, insbesondere `custom_components/local_ems/`, steht unter der **GNU GPL-3.0-or-later**. Der vollständige Lizenztext liegt in [`LICENSE`](LICENSE). Die Abgrenzung gegenüber Fremdcode erläutert [`LICENSE_SCOPE.md`](LICENSE_SCOPE.md).

**Fremdkomponenten, übernommene MIT-lizenzierte App-Bestandteile und externe Runtime-Images** behalten ihre jeweiligen Lizenzbedingungen. Copyright-Hinweise und Herkunft sind unter [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) dokumentiert. Die GPL für unsere eigenen Teile ist keine Umlizenzierung fremder Werke.

## Local EMS 0.2.0b1 – Geräteverwaltung

Im bestehenden Local-EMS-Integrationseintrag unter **Konfigurieren** können
mehrere **Schaltverbraucher** (Heizstäbe, Heizlüfter, sonstige Geräte) und
**Wallboxen** hinterlegt, geändert und entfernt werden. Ebenfalls
konfigurierbar sind die Datenquellen für Netzleistung, PV, Hausverbrauch,
Batterieleistung und SoC.

- Schaltverbraucher: `switch.*`, Nennleistung, optionaler Leistungssensor,
  Priorität, Mindestlauf-/Ausschaltzeit und Überschussreserve.
- Wallboxen: Ladeleistungssensor, optionale Ladefreigabe,
  optionale Ladestromzahl, Fahrzeugstatus, Phasen, Maximalstrom, Priorität.
- Übersicht: zusätzliche native Zähler- und Statussensoren im EMS-Gerät.
- Speicherung: ausschließlich HA-Config-Entry-Optionen, keine YAML-Datei.

**Wichtig:** Alle neuen Aktor-Entitäten werden in dieser Version nur
hinterlegt und gelesen; **kein automatisches Schalten und keine
Ladestromregelung**. Die spätere Überschussautomatik wird nach
Validierung der Messwerte und Schaltgrenzen entwickelt.

Details: [Geräteverwaltung](docs/local-ems-devices.md).

### Local EMS 0.2.0b2 – Einheitsspezifische Auswahl

Die Konfigurationsdialoge filtern HA-Entitäten jetzt nach Einheit: Wh/kWh
für importierte Energie, W/kW für Leistung, % für Batterie-SoC und A für
den Wallbox-Ladestrom. Es sind keine manuellen Änderungen an bestehenden
Gerätezuordnungen notwendig. Details stehen in
[`docs/local-ems-devices.md`](docs/local-ems-devices.md).

## Local EMS 0.3.0b1 – herstellerunabhängige Netzfreigabe

Neu: Über **Konfigurieren → Netz-/EPS-Sicherheit und Betriebsmodus**
lassen sich Statuswerte eines beliebigen Wechselrichters, optional ein
physischer Netzmeldekontakt, der Smartmeter-Heartbeat und erlaubte
Wechselrichter-Betriebsmodi zuordnen. Der Zustand wird als HA-Entitäten
veröffentlicht. Die Eingaben verwenden **keine** festen Sofar-Register oder
andere herstellerspezifische Werte.

**Sicherheit:** Die EMS-Hauptfreigabe steht nach einem Upgrade standardmäßig
auf AUS. Diese Version erzeugt eine *Lastabwurfanforderung*, führt aber
**keine physischen Schaltbefehle** aus. Damit ist die EPS-Abschaltung noch
nicht technisch umgesetzt. Details:
[`docs/local-ems-devices.md`](docs/local-ems-devices.md).

## Local EMS 0.4.0b1 – eigene Energieflusskarte

Local EMS liefert nun **eine eigene, integrierte Dashboard-Karte** mit
PV, Netz, Batterie und Hausverbrauch. Die bisherige `power-flow-card-plus`
ist dafür nicht mehr erforderlich. Die Geräte-/Sensor-Entitäten werden
einmalig im EMS hinterlegt; eine Dashboard-Karte benötigt nur:

```yaml
type: custom:local-ems-flow-card
```

Die Karte wird über die Integration ausgeliefert. In Storage-Dashboards
versucht das EMS die JS-Ressource automatisch zu registrieren; bei
YAML-Ressourcenverwaltung ist eine einmalige Ressourceneintragung nötig.

[Einrichtung, Sensorzuordnung und Grenzen](docs/local-ems-flow.md).

## Local EMS 0.4.0b2 – Power-Flow-Stil und Energy-Dashboard-Datenquellen

Die integrierte Karte `custom:local-ems-flow-card` zeigt nun **runde, farbig
umrandete Energiefluss-Knoten und animierte Punkte** in der vertrauten
Anordnung PV oben, Netz links, Haus rechts, Batterie unten. Kein Sankey.

Die Leistungsquellen werden standardmäßig **lesend aus den bestehenden
Energy-Dashboard-Einstellungen** (`stat_rate` und `power_config`) übernommen.
Eine fehlende Echtzeit-Leistung kann alternativ aus den EMS-Zuordnungen
kommen; `source_mode: ems` erzwingt diese Quellen. **Wh/kWh-Zähler werden
nicht als momentane W-Werte fehlinterpretiert.** Die Sicherheits-/EPS-Quellen
bleiben separat konfigurierbar.

[Details zur integrierten Energieflusskarte](docs/local-ems-flow.md).

## Local EMS 0.5.0b1 – 15-Minuten-Ist-Durchschnitt und Gauge

Der native Sensor **Quarter actual average demand** (`quarter_average_kw`)
berechnet den tatsächlich beobachteten Viertelstunden-Ist-Durchschnitt
aus seit Intervallbeginn bezogenen kWh geteilt durch die verstrichenen
Stunden. Er ist ausdrücklich von `committed_kw` (E × 4) und
`forecast_kw` (Endprognose) getrennt.

Zusätzlich ist ein eigener Gauge enthalten, der Ist-Durchschnitt,
Prognose, Warnschwelle, Grenze und Restzeit ohne manuelle Quellenzuordnung
anzeigt:

```yaml
type: custom:local-ems-peak-gauge-card
```

Die Karte nutzt die **bereits registrierte Local-EMS-JavaScript-Ressource**
und vorhandene Daten des HA Coordinators. Kein eigenes Messarchiv, kein
zusätzliches HACS-Card-Repository und keine neuen Steuerungsbefehle.
[Beschreibung und Grenzen](docs/local-ems-peak-gauge.md).


## Local EMS 0.5.0b7 – Batterie-Vorzeichen aus der Integration

Die Energieflusskarte übernimmt bei automatischer Quellenwahl jetzt den
**konfigurierten Local-EMS-Batteriesensor einschließlich der Option
„Batterieleistung umkehren“ und des zugeordneten SoC**, auch wenn das
Home Assistant Energy Dashboard einen eigenen Batterie-Leistungshelfer
enthält. Die Standardkarte benötigt dafür weiterhin nur
`type: custom:local-ems-flow-card`. Netz- und PV-Quellen können
unverändert aus dem Energy Dashboard kommen.

`source_mode: energy` erzwingt bei Bedarf die Energy-Dashboard-
Quellen; `source_mode: ems` verwendet die EMS-Zuordnungen für alle
Leistungswerte. Ein `invert_battery_power`-Override in der Karten-YAML
bleibt möglich. Details: [Energieflusskarte](docs/local-ems-flow.md).

## Local EMS 0.5.0b6 – Batterie-Vorzeichen in allen Quellenmodi korrigierbar

Die Karte `custom:local-ems-flow-card` unterstützt jetzt die explizite
Option `invert_battery_power: true|false` auch bei Quellen aus dem
Energie-Dashboard. Mit `source_mode: ems` und
`invert_battery_power: false` wird ein Batteriesensor mit
**positiv = Entladung** korrekt interpretiert, unabhängig von einer
früheren Invertierungsoption in der Local-EMS-Einrichtung. Bei vollständig
manueller `entities:`-Konfiguration ist weiterhin
`entities.battery.invert_state` zu verwenden.
[Details und Testhinweise](docs/local-ems-flow.md).

## Local EMS 0.5.0b5 – Original Power Flow Card Plus eingebettet

Unsere bisher selbst gezeichnete `custom:local-ems-flow-card` verwendet ab
0.5.0b5 den **originalen Renderer und die originale Energieflussberechnung**
der aktuellen Originaldistribution **Power Flow Card Plus v0.4.0-beta.1**.
Es handelt sich um den am 8. November 2026 veröffentlichten Build im
Upstream-Repository `flixlix/power-flow-card-plus` (Commit `d9f3a925`).
Die Datei ist lokal mitgeliefert; eine zweite HACS-Installation entfällt.
Bestehende `custom:local-ems-flow-card`-Dashboards behalten dieselbe Karten-ID.

Ein eigenständiger, überschaubarer Adapter übergibt die Energy-Dashboard-
oder EMS-Leistungswerte nach Normierung von Einheiten und Vorzeichen.
Die Originalkarte übernimmt Layout, Flussverteilung und Animationen.
Die eigene 15-Minuten-Auswertung sowie die EMS-Netz-/EPS-Sicherheitslogik
bleiben davon unabhängig. Für alle neuen Diagrammstände sind Tests mit
realen Home-Assistant-Daten erforderlich; Beta bleibt Beta.

**Credits und Lizenz:** [Power Flow Card Plus – flixlix](https://github.com/flixlix/power-flow-card-plus), MIT,
Copyright (c) 2023–2026 flixlix. Vollständiger Original-Lizenztext:
[vendor/LICENSE-PFCP](custom_components/local_ems/frontend/vendor/LICENSE-PFCP).
Details zur exakten Version und Anpassung:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) und
[Flow-Card-Dokumentation](docs/local-ems-flow.md).


## Local EMS 0.5.0b8 – Monatsspitze

Native Leistungsentität `Monthly peak demand` (kW): höchster bestätigter Netzbezugs-Mittelwert abgeschlossener lokaler Viertelstunden im laufenden Monat. Native HA-Zustandswiederherstellung, Recorder-Rekonstruktion, Qualitäts-/Abdeckungsattribute und Monatswechsel; keine Forecasts oder zusätzliche Verbrauchsdatenbank. Details: [Local EMS – Monatsspitze](docs/local-ems.md#monatsspitze-ab-050b8).


## Local EMS 0.5.0b9 – wirtschaftliches Leistungsziel

Optionale, standardmäßig deaktivierte Empfehlung auf Basis bestätigter exakter Monatsspitzen, begrenzt durch die bestehende feste Leistungsgrenze. Einrichtung unter Konfigurieren → Wirtschaftliches Leistungsziel. Keine tatsächliche Verbraucher- oder Batteriesteuerung. [Berechnung und Grenzen](docs/local-ems.md#wirtschaftliches-leistungsziel-050b9-kandidat).
