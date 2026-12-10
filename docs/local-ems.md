# Local EMS: Architektur und Umsetzungsstand

**Entwicklungsstand:** 0.5.0b9 (wirtschaftliches Leistungsziel, [PR #56](https://github.com/riederch/ha-apps/pull/56)), 10.12.2026. Vorherige geprüfte Basis: 0.5.0b8 ([PR #53](https://github.com/riederch/ha-apps/pull/53)). Beta, ausschließlich lesende Geräteintegration. Produktive Standortabnahme und Abgleich mit den Netzbetreiberwerten sind offen.

## Ziel

Ein lokales, modular erweiterbares Home Energy Management System (HEMS) als
Home-Assistant-Custom-Integration. Es verwendet die vorhandenen
Home-Assistant-Integrationen und den Recorder, speichert **keine zweite
Verbrauchsdatenbank** und übernimmt **keine sicherheitskritische Netzregelung**.

### Module und Umsetzungsstand

| Modul | Realisiert bis 0.5.0b9 | Weiterentwicklung |
|---|---|---|
| Viertelstunden-Peak-Monitor | Netzbezugsenergie, Ist-Durchschnitt, committed, Prognose, Warnung und Restbudget | Abgleich mit offiziellen Messwerten, Langzeitbetrieb |
| Monatsspitze | Maximum abgeschlossener Viertelstunden im lokalen Kalendermonat, native HA-Entität, RestoreSensor, Recorder-Recovery, Abdeckung und Vormonatswert | Standortabnahme und Vergleich mit der leistungsabhängigen Netzabrechnung |
| Wirtschaftliches Leistungsziel | Optionaler Basiswert und exakte beobachtete Monatsspitze; feste Leistungsgrenze bleibt Obergrenze | Separat abgenommene Regler- und Aktorikmodule |
| Geräteverwaltung | Registry flexibler Verbraucher und Wallboxen über UI; Status und geschätzte Leistung | Koordination von Priorität, Mindestlaufzeit und Überschussreserve |
| Energiefluss | Herstellerneutrale HA-Leistungsquellen, Vorzeichen-Normierung, eingebetteter Original-PFCP-Renderer | Weitergehende Energiebilanz und Überschussoptimierung |
| Netz-/EPS-Sicherheit | Beobachtung von Netzzustand, Kontakt, Heartbeat und Modus; fail-closed Freigabe, Lastabwurfanforderung | Separate, validierte Aktorik; keine sicherheitskritische Netzschutzfunktion im EMS-Core |
| Wallbox/PV/Batterie-Regelung | Konfiguration und Beobachtung der Quellen und Geräte | Aktive Überschussnutzung, Ladestromregelung, Entladebudget/SoC-Reserve, koordinierte Schreibzugriffe |

Die Geräte- und Freigabelogik ist in
[Geräteverwaltung](local-ems-devices.md) beschrieben, die Visualisierung
in [Energiefluss](local-ems-flow.md) und [Peak-Gauge](local-ems-peak-gauge.md).

## Architekturprinzipien

- **Einheiten und Vorzeichen:** Bezug positiv, Einspeisung negativ; Batterie
  positiv beim Entladen, negativ beim Laden; Leistung in kW, Energie in kWh.
- **Datenquellen:** Über UI konfigurierte HA-Entitäten. Für Peak Monitor
  ausdrücklich ein monoton steigender, *nur Netzbezug* messender Wh/kWh-Zähler
  (am Hausanschluss z. B. \`sensor.kng_p_in\`). Keine saldierte Leistung und kein
  Energy-Dashboard-Datenfeed als Ersatz für Echtzeitwerte.
- **Datenhaltung:** Home Assistant Recorder liefert die verfügbare Rohhistorie.
  Viertelstundenmonitor und Monatsspitze halten begrenzte flüchtige
  Stichprobenpuffer. Die Monatsspitze verwendet zusätzlich die HA-native
  RestoreSensor-Zustandswiederherstellung für ihren abgeleiteten Aggregat-
  Checkpoint; ihre Entitätszustände können vom HA Recorder aufgezeichnet
  werden. Keine eigene Rohhistorie, keine direkten SQL-Abfragen, keine
  zusätzliche Verbrauchsdatenbank.
- **Zeit:** Feste Uhrzeitfenster 00, 15, 30, 45 Minuten, lokale HA-Zeitzone.
  DST-Sprünge werden als unterschiedliche UTC-Fenster behandelt.
- **Ausfallsicherheit:** Bei fehlendem Messwert, veraltetem Sample, unmöglichem
  Zählerreset oder nicht rekonstruierbarem Viertelstundenstart keine gültige
  Prognose. Keine stillschweigende Annahme "0 kWh".
- **Wirkungsbereich:** Die aktuelle Beta ist gegenüber Geräten ausschließlich
  lesend; Einstellungen/Registry werden über HA verwaltet. Keine Sofar-,
  Wallbox- oder Netzbetreiber-Schreibbefehle; Freigaben sind keine Aktorik.

## Formeln

Mit \`E\` = seit Viertelstundenbeginn aus dem Netz bezogene kWh,
\`P_trend\` = kurzfristige durchschnittliche Bezugsleistung in kW und
\`t\` = verstrichene Minuten:

- \`E_budget = P_limit * 0.25 h\`
- \`P_committed = 4 * E\`
- \`P_forecast = 4 * [E + P_trend * (15 - t) / 60]\`
- \`P_allowed_remaining = (E_budget - E) / remaining_hours\`
- \`minutes_to_limit = 60 * (E_budget - E) / P_trend\`, sofern der
  Schwellenwert bei unverändertem Trend *innerhalb der laufenden Viertelstunde*
  erreicht wird. Andernfalls ist der Wert unbekannt.

\`P_committed\` ist eine bereits gesicherte Untergrenze für den
Viertelstundenmittelwert. Die Prognose ist ausdrücklich keine Messung.

## Datenqualität

Die viertelstundengenaue Zuordnung setzt einen bekannten Zählerstand am
Zeitfensterbeginn voraus. Wenn der Smartmeter dort keinen Messwert liefert,
kann die Grenze zwischen dem letzten davor und ersten danach gemeldeten Wert
linear interpoliert werden. Das wird als \`estimated_boundary\` ausgewiesen.
Bei zu großen Lücken wird kein zuverlässiger Viertelstundenwert behauptet.

**Validierung für abrechnungsrelevante Zwecke:** Die vom EMS errechneten
Viertelstundenwerte sind gegen die offiziellen Viertelstundenwerte von Kärnten
Netz zu prüfen. Solange dies nicht erfolgt ist, ist die Funktion nur eine
informative Warnung und darf keine Vertragserfüllung oder Netzgrenze
garantieren.

## Repository und Installation

Das Repository enthält bereits **Home-Assistant-Apps**; diese bleiben in
ihren bisherigen Unterverzeichnissen. Die zusätzliche Integration lebt unter
\`custom_components/local_ems/\`, mit \`hacs.json\` im Repository-Stamm.
HACS installiert nur die Integration, nicht die Apps. Der HA-App-Store
bleibt von der Integrationsverwendung getrennt.

## Ursprüngliche Abnahmekriterien für 0.1

- Einrichtung und Grenzwertänderung über die HA-Oberfläche (kein YAML).
- Keine SQL-Abfragen, kein zweites Verbrauchsarchiv.
- Auskunft über aktuelle Viertelstundenenergie, aufgelaufene Leistung,
  Endprognose, verbleibendes Budget, Restleistungsbudget und Minuten bis Limit.
- Warnung und Datenqualitätsstatus als native HA-Entitäten.
- Einheitstests für Zählerreset, Neustart-/Datenlücke, Viertelstundenende,
  Fortschreibung und DST-Wechsel.
- Testbetrieb mit dem KNG-Zähler, ohne Verbraucher zu schalten.

## Bekannte Grenzen (weiterhin gültig)

- Geringe Zähleraktualisierungsraten können Kurzfristprognosen verfälschen.
- Datenlücken können nicht immer aus dem Recorder rekonstruierbar sein.
- Bereits abgerechnete historische Viertelstunden sind nur dann exakt
  rekonstruierbar, wenn die ursprünglichen Zeitreihendaten verfügbar sind.
- Selbstverbrauch und Einspeisung werden im Peak Monitor **nicht verrechnet**:
  nur der Zähler für echten Netzbezug zählt.
- Die Monatsspitze basiert auf bestätigten abgeschlossenen Intervallen;
  fehlende Rohdaten oder Heartbeats können ihre Abdeckung einschränken.
  Bei plötzlichem Stromausfall hängt die Wiederherstellung vom zuletzt durch
  HA gesicherten Checkpoint und der noch verfügbaren Recorder-Historie ab.
  Die Integration garantiert keine lückenlose Abrechnungshistorie.

## Stille Messwerte / Aktualisierungen ohne Zähleränderung

Der Coordinator überwacht neben `state_changed` auch `state_reported` für den
gewählten Verbrauchszähler. Wenn der Zähler bei 0 W unverändert bleibt, ist
ein erneutes HA-Update dennoch ein Mess-Heartbeat. Die Integration führt
keine eigene dauerhafte Roh-Verbrauchshistorie. Die Monatsspitze beobachtet
beide Ereignistypen separat, hält einen begrenzten Intervallpuffer und
speichert lediglich das abgeleitete Aggregat über HA.

## Installation über HACS (ältere HA-Versionen)

**HA 2026.11+:** Der neue Marketplace verlangt eine eigenständige Quelle ohne HA-OS-Apps. Die Auslagerung ist unter [Issue #39](https://github.com/riederch/ha-apps/issues/39) dokumentiert. Bestehende Config-Entries und Dateien bleiben erhalten, bis der Quellenwechsel geprüft ist.

Die Integration befindet sich im Repository `riederch/ha-apps` auf `main`
und wird als benutzerdefinierte HACS-Integration installiert. Die
Geräteverwaltung wird über den bestehenden Integrationseintrag unter
**Konfigurieren** geöffnet. Keine YAML-Datei erforderlich. Bei einem
Update auf 0.5.0b8 wird die Monatsspitze automatisch registriert; HA-Neustart
nach dem HACS-Download. Bereits vergebene Entitäts-IDs und Optionen werden
nicht migriert oder umbenannt. Vor aktivem Schaltbetrieb (erst in einer
späteren Version) sind gesonderte Gerätetests und Freigaben erforderlich.

**HACS-Validierung:** Das gemeinsame `ha-apps`-Repository enthält
gleichzeitig Home-Assistant-Apps und diese Custom-Integration. Der HACS-Check
prüft das ganze GitHub-Repository: Beschreibung, Topics und eine sauber
geklärte Repository-Lizenz sowie die Branding-Assets (`icon.png`).
Diese Metadaten sind derzeit noch offen; sie werden **nicht** durch das
Anlegen von `hacs.json` ersetzt. Eine pauschale Lizenz für vorhandenen
Fremdcode darf nicht ohne Prüfung hinzugefügt werden.

## Dokumentierter Validierungsstand

Der Funktionsstand 0.5.0b8 wurde als PR #53 implementiert und nach
`main` gemergt (Commit
[`05c1273`](https://github.com/riederch/ha-apps/commit/05c12733f9a16dbb5c3ce59de4f8fa432457db0b)).
Auch die anschließenden Workflows auf diesem Commit waren erfolgreich.

| Prüfung | Ergebnis / Nachweis |
|---|---|
| Python-Rechenkern und Regressionen | 65 Tests bestanden |
| Frontend | 59 Tests bestanden |
| Isolierter HA-Laufzeittest | HA Core 2026.12.1, echter SQLite-Recorder, künstliche Zählerdaten, zwei unabhängige HA-Prozesse; bestanden |
| [Local EMS tests auf main](https://github.com/riederch/ha-apps/actions/runs/48494516621) | Erfolgreich (Core, Frontend, Laufzeit) |
| [Integrationsvalidierung auf main](https://github.com/riederch/ha-apps/actions/runs/48494516630) | Hassfest und HACS erfolgreich; Katalog-Metadatenausnahmen bestehen fort |
| [Release-Gate auf main](https://github.com/riederch/ha-apps/actions/runs/48494516610) | Erfolgreich |
| Tatsächliche HA-Installation / KNG-Zähler | Noch nicht abgenommen |
| Abrechnungsrelevante Übereinstimmung | Vergleich mit offiziellen Viertelstundenwerten offen |
| Aktive Verbrauchersteuerung | Nicht implementiert, nicht abgenommen |

Die synthetische Laufzeitprüfung ist kein Ersatz für die Standortabnahme.
Die isolierte Testumgebung besitzt keinen externen Netzwerkzugriff;
HA-eigene Analytics-/Marketplace-Setupfehler im Testprotokoll waren
außerhalb des Local-EMS-Prüfumfangs. Die beiden Testphasen haben bestanden.
Die Merge-Freigabe wurde in PR #53 dokumentiert; eine unabhängige
GitHub-Review liegt nicht vor.

## HACS: eigene Quelle vs. öffentlicher Katalog

Diese Integration wird als **benutzerdefiniertes Repository** in HACS
verwendet. Der CI-Lauf prüft die Integrationsstruktur, das Manifest,
Branding und HACS-Konfiguration.

Die **Katalog-Metadatenprüfungen** für `description` und `topics` sind
im HACS-Action-Workflow ausdrücklich als Ausnahme dokumentiert. Die
README-/Architekturdokumentation ersetzt diese Repository-Metadaten nicht. Diese Angaben sind für eine öffentliche Katalog-Aufnahme
weiterhin erforderlich und **nicht als erledigt zu betrachten**.

Der `license`-Check wird nur auf PR-Branches übersprungen, da GitHubs
Lizenz-API die `LICENSE` auf dem Default-Branch auswertet. Auf `main`
wird der Lizenz-Check erneut vollständig durchgeführt. Falls die Lizenz
danach nicht erkannt wird, bleibt die HACS-Validierung offen.

Empfohlene GitHub-Metadaten: Beschreibung `Home Assistant apps and a local,
modular Home Energy Management System (EMS) integration`, Topics
`home-assistant`, `hacs`, `ems`, `energy-management`.

Der HACS-CI-Status mit konfigurierten Ausnahmen ist **keine Freigabe für
den öffentlichen HACS-Katalog**. Ein Standorttest mit der tatsächlich
installierten Home-Assistant-Version und KNG-Smartmeter-Daten ist
zusätzlich zum bestandenen isolierten CI-Laufzeittest notwendig.

## Fix 0.1.0b2: Anzeige unter Integrationen statt Helfern

Im ersten Release war `integration_type: helper` gesetzt. Dies führt
dazu, dass Home Assistant die Konfiguration unter **Helfer** einordnet.
Das ist für den modularen EMS-Core mit mehreren angebundenen Systemen
falsch. Ab `0.1.0b2` ist der Manifesttyp `hub`, sodass Home Assistant
die Integration unter **Einstellungen → Geräte & Dienste → Integrationen**
aufführt.

**Update:** HACS → Local EMS → aktualisieren, anschließend Home Assistant
neu starten. Die bestehende Config-Entry, die Quellsensor-Zuordnung und
die von HA vergebenen Entity-IDs werden durch die Typkorrektur nicht
automatisch gelöscht oder umbenannt. Keine manuelle Änderung in
`.storage` und keine neue YAML-Datei erforderlich.

Falls die Integration danach weiterhin fehlt, **Einstellungen → System →
Protokolle** nach `local_ems` bzw. `custom_components.local_ems` durchsuchen.
Der Laufzeittest ist getrennt von Manifest-/HACS-CI zu validieren.

## Viertelstunden-Ist-Durchschnitt und Gauge (ab 0.5.0b1)

Neu ist der native Sensor `quarter_average_kw`: tatsächliche bisherige
Netzbezugsenergie **geteilt durch die bisher gemessene Zeit**.
Diese Kennzahl ist getrennt von `committed_kw` (`E × 4`) und
`forecast_kw` (Prognose bis zum Intervallende).

Ein mit Local EMS ausgelieferter, automatisch konfigurierter Gauge nutzt
die eingestellten Warn- und Grenzwerte, zeigt den Ist-Durchschnitt als
Zeigerwert und die Prognose darunter. In der HA-Dashboard-Konfiguration
genügt:

```yaml
type: custom:local-ems-peak-gauge-card
```

[Details zum neuen Gauge](local-ems-peak-gauge.md).

## Historische Entscheidungen und Gründe (16.11.2026)

Das versionierte [Local-EMS-Entscheidungspaket](../custom_components/local_ems/decisions/README.md)
hält ursprüngliche Ziele, verworfene Alternativen, technische Randbedingungen,
Quellenabdeckung und offene Abnahmen fest. Es ist eine historische Referenz und
ersetzt keine aktuelle Funktionsprüfung. Der Löschbereitschaftstest nach A1
ist dort ausdrücklich als noch nicht bestanden dokumentiert.


## Monatsspitze (ab 0.5.0b8)

Die native Leistungsentität **Monthly peak demand** (üblicherweise
`sensor.local_ems_monthly_peak_demand`) zeigt das Maximum der
abgeschlossenen lokalen 15-Minuten-Intervalle des aktuellen Kalendermonats.
Sie verwendet denselben konfigurierten kumulativen Netzbezugszähler wie der
Peak Monitor: `P = (Zählerstand Ende - Zählerstand Beginn) × 4` in kW.
Momentanleistung, Ist-Durchschnitt einer Teilviertelstunde, committed-Wert
und Prognose erhöhen die Monatsspitze nicht.

- Zwei tatsächlich gemessene oder innerhalb von maximal drei Minuten
  interpolierbare Viertelstundengrenzen sind erforderlich. Keine
  Extrapolation; Zählerresets, explizit ungültige Samples und fehlende
  Grenzen ergeben keinen gültigen Viertelstundenwert.
- Die Entität hält den höchsten bestätigten Wert (auch bei vorübergehend
  ausgefallener Quelle), Zeitpunkt der Spitzenviertelstunde und
  Grenzqualität. Sie setzt am lokalen Monatsbeginn auf unbekannt zurück,
  bis eine gültige neue Viertelstunde vorliegt. Die letzte Viertelstunde
  des Vormonats bleibt dem Vormonat zugeordnet (Attribut previous_month).
- Attribute valid_quarters, missing_quarters, pending_quarters,
  expected_completed_quarters und coverage zeigen die Datenabdeckung.
  coverage=complete bedeutet, dass alle bisher beendeten Viertelstunden
  rekonstruiert wurden; es ist **keine** abrechnungsrechtliche Freigabe.
- HA Recorder liefert beim Start verfügbare Rohdaten in Sechs-Stunden-
  Blöcken. Keine künstliche Startprobe aus einem älteren Zählerstand.
  Recorder-Aufbewahrung, nicht aufgezeichnete Heartbeats und Ausfälle
  können zu fehlenden Viertelstunden führen. Eine Teilrekonstruktion
  ist als solche erkennbar, auch wenn ein Maximalwert vorhanden ist.
- Die HA-native RestoreSensor-Zustandswiederherstellung erhält nur den
  abgeleiteten Monatsaggregat-Checkpoint (Maximalwert, Zeitpunkt,
  Zähler und Fortsetzungsgrenze). Keine zweite Rohhistorie oder eigene
  Verbrauchsdatenbank. Ein anderer Netzbezugszähler oder eine geänderte
  HA-Zeitzone nach Reload verwirft den inkompatiblen Checkpoint.
  Die Entität nutzt die HA-Leistungsgeräteklasse und measurement-Statistik.
- Live-Samples einschließlich unveränderter Heartbeats werden wie
  bisher über HA-Ereignisse beobachtet. Nur ein kurzer Viertelstunden-
  Puffer bleibt im Speicher. Bei Initialrekonstruktion können
  zwischenzeitliche Live-Samples kurz gepuffert werden.

### Entitätsvertrag

| Feld | Bedeutung |
|---|---|
| Zustand (kW) | Maximum der bestätigten abgeschlossenen Viertelstunden; unbekannt, solange keine gültige Viertelstunde vorliegt |
| `month`, `timezone`, `source_entity` | Lokaler Abrechnungsmonat, HA-Zeitzone, konfigurierter Netzbezugszähler |
| `peak_quarter_start`, `peak_quality` | UTC-Startzeit der Spitzenviertelstunde; exact oder estimated_boundary |
| `valid_quarters`, `missing_quarters`, `pending_quarters`, `expected_completed_quarters` | Bestätigte, fehlende, noch ausstehende und erwartete beendete Viertelstunden |
| `coverage` | reconstructing, pending, partial oder complete |
| `previous_month` | Verfügbares Aggregat des Vormonats oder null; keine vollständige eigene Monatshistorie |
| `checkpoint` | HA-nativer Wiederherstellungszustand, kein öffentliches Konfigurationsfeld |

Messprinzip: `P_quarter = 4 × (E_end - E_start)` (kW bei kWh);
`P_month = max(P_quarter)` über gültige abgeschlossene Intervalle.
Beispiel: 2,8 kWh ergeben 11,2 kW. Ein späterer niedrigerer Viertelstundenwert
ändert die Spitze nicht. Eine fehlende Viertelstunde ist kein Nullwert;
eine tatsächlich beobachtete Viertelstunde mit null Netzbezug ist gültig.
Der Vormonatswert ist nur soweit verfügbar, wie er zuvor erfasst oder
wiederhergestellt wurde.

Die vorhandenen Forecast-/Gauge-Entitäten, deren IDs und Grenzwerte
bleiben unverändert. Kein Eingriff in Geräte oder Netzregelung.
Offizielle Viertelstundenwerte von Kärnten Netz sind weiterhin der
Referenzmaßstab; vor abrechnungsrelevanter Nutzung ist ein realer
HA-Laufzeit-/Datenvergleich erforderlich.


### Laufzeit-Abnahme der Monatsspitze

Der CI-Job `Home Assistant 2026.12.1 monthly peak runtime` startet eine
isolierte Home-Assistant-Core-Instanz mit temporärer Konfiguration, echtem
SQLite-Recorder und künstlichem Netzbezugszähler. Geprüft werden der UI-Config-
Flow, Entitätsregistrierung, Recorder-Rekonstruktion, live `state_changed` /
`state_reported`, ein ungültiges Intervall, Config-Entry-Reload, ein zweiter
HA-Prozess mit nativer Zustandswiederherstellung und der lokale Monatswechsel.
Nur der Uhrzeitgeber der Monatsspitze wird im Test auf definierte historische
Zeitpunkte gesetzt; es wird kein produktives HA-System angesprochen.


## Wirtschaftliches Leistungsziel (0.5.0b9, Kandidat)

Unter **Konfigurieren → Wirtschaftliches Leistungsziel** ist die zusätzliche Berechnung standardmäßig deaktiviert. Der konfigurierbare Basiswert startet bei 3 kW (Beispielwert, keine Tarifvorgabe). Die vorhandene feste Leistungsgrenze bleibt unverändert und ist die absolute Obergrenze dieser Empfehlung. Das wirtschaftliche Ziel ist `min(feste Grenze, max(Basiswert, exakt beobachtete Monatsspitze))`. Eine unvollständige Historie mit einer bestätigten exakten Spitze liefert lediglich einen beobachteten unteren Grenzwert; fehlende Viertelstunden erhöhen ihn nicht. Geschätzte, fremde, laufende, rekonstruierende oder aus einem anderen Monat stammende Daten fallen auf den gekappten Basiswert zurück. Der Sensor `sensor.local_ems_economic_demand_target` (tatsächliche Entity-ID abhängig von Registry) enthält Grund, Datenabdeckung und verwendete Grenzwerte. Prognosen und laufende committed-Werte verändern das wirtschaftliche Ziel nicht. Beim lokalen Monatswechsel wird der Basiswert wieder verwendet, bis ein neuer exakter abgeschlossener Wert vorliegt.

Die Berechnung ist ausschließlich eine Empfehlung. Keine Service-Aufrufe, keine Änderungen der bestehenden Warnschwelle, keine Änderung der HA-Grid/EPS-Freigabe, keine Sofar-/Wallbox-/Verbraucherbefehle. Der feste Grenzwert ist kein zertifizierter elektrischer Schutz; die offizielle Abrechnungsübereinstimmung und reale Aktorik benötigen eigene Abnahme. Die spätere Regelung muss den tatsächlichen Messwert, Datenqualität und Sicherheitsfreigabe separat berücksichtigen.

Der zusätzliche isolierte HA-Test prüft die tatsächliche Options-UI, standardmäßig deaktivierten Sensor, exakte Spitzenfortschreibung, fehlende Viertelstunde, Reload, Neustart und Monatswechsel. Er verwendet ausschließlich synthetische Zählerwerte.
