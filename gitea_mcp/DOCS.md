# Gitea MCP

Diese App ist ein schlanker Home-Assistant-Wrapper um den offiziellen Gitea MCP Server `1.13.0`.
Sie startet den Upstream-Server im Streamable-HTTP-Modus und reicht den vom MCP-Client gesendeten Bearer-Token pro Request an Gitea weiter. Der Token wird nicht in der Home-Assistant-App-Konfiguration gespeichert.

## Voraussetzungen

- Eine erreichbare Gitea-Instanz, beispielsweise die Gitea-App aus diesem Repository.
- Ein persönlicher Gitea-Zugriffstoken.
- Für externe MCP-Clients ein abgesicherter HTTPS-Endpunkt, beispielsweise über Cloudflare Tunnel.

## Konfiguration

```yaml
gitea_host: http://homeassistant.local:3000
insecure: false
read_only: false
debug: false
```

`read_only: true` startet den offiziellen Server mit `--read-only` und stellt nur lesende MCP-Tools bereit.

`insecure` darf nur bei einer HTTPS-Verbindung mit nicht vertrauenswürdigem Zertifikat aktiviert werden.

## MCP-Endpunkt

Nach dem Start ist der lokale Endpunkt:

```text
http://HOME-ASSISTANT-IP:8080/mcp
```

Der MCP-Client sendet den Gitea-Token als Header:

```http
Authorization: Bearer <GITEA_TOKEN>
```

Der Token wird dadurch nicht dauerhaft in der App gespeichert.

## Update von 1.8.0-rch3 auf 1.11.0-rch1

Die offizielle MCP-Runtime wird auf das publizierte Multi-Arch-Container-Image
`docker.gitea.com/gitea-mcp-server:1.11.0` umgestellt.
Die bestehende Python-Bridge, `read_only`, das Anmeldeverfahren (Bearer-Token
pro Request), der lokale HTTP-Backend-Port 8081 und der öffentliche
MCP-Endpunkt `/mcp` auf Port 8080 bleiben unverändert. Die App speichert
weiterhin selbst keine Repository- oder Gitea-Daten.

**Validierung vor dem Merge:** Docker-Image muss auf `amd64` und `aarch64`
bauen. Nach Installation die vollständige MCP-Tool-Liste erneut laden
und gegen die eigene Gitea-Instanz prüfen: `tools/list`,
`get_file_contents` mit `structuredContent`, Abschnittslesen,
`read_only`, fehlerhafte Token (401) und die beiden Binär-Upload-Tools
einschliesslich SHA-256. Die aktuelle Bridge wird nicht neu geschrieben,
um die Kompatibilitätsänderungen isoliert prüfen zu können.

Der aktuell veröffentlichte Go-Modulstand kann gegenüber dem verfügbaren
Container-Tag voraus sein. Diese App pinnt absichtlich das tatsächlich
veröffentlichte und per CI getestete Image-Tag, nicht `latest` oder
ein nur als Modul angekündigtes Release.

Rollback: `1.8.0-rch3`; die App hat keine eigene Datenbank und keine
Datenmigration. Danach den MCP-Client erneut verbinden.

## Migration von 1.6.0

Die App speichert selbst keinen Zustand. Beim Upgrade auf `1.8.0-rch1` bleiben `gitea_host`, `insecure`, `read_only`, `debug`, Port `8080`, `/mcp` und der Bearer-Token-Passthrough unverändert.

Gitea MCP 1.8.0 unterstützt neuere MCP-Protokollstände und hat Änderungen an der angebotenen Tool-Oberfläche. Nach dem Upgrade sollte ein MCP-Client die Verbindung einmal neu aufbauen bzw. seine Tool-Liste neu laden. Eine Datenmigration ist nicht erforderlich.

Weitere Rollback-Hinweise stehen in [`../MIGRATIONS.md`](../MIGRATIONS.md).

## Update auf 1.8.0

Von `1.7.0-rch1` auf `1.8.0-rch1` bleiben App-Optionen und Endpunkt unverändert. Nach dem Neustart muss der MCP-Client seine Tool-Liste neu abfragen; die Funktion der tatsächlich verwendeten Tools ist gegen die Gitea-Instanz zu prüfen.

## Architektur

```text
MCP-Client
    |
    | Authorization: Bearer <GITEA_TOKEN>
    v
Gitea MCP 1.13.0 :8080/mcp
    |
    v
Gitea
```

Die App enthält keinen eigenen Fork des MCP-Servers und kompiliert keinen fremden Quellcode. Das offizielle Multi-Arch-Image `docker.gitea.com/gitea-mcp-server:1.13.0` dient als Binärquelle; der lokale Wrapper ergänzt nur Home-Assistant-Konfiguration und Startparameter.

## ChatGPT

ChatGPT kann lokale IP-Adressen nicht direkt erreichen. Veröffentliche daher ausschließlich den MCP-Dienst über einen abgesicherten HTTPS-Reverse-Proxy oder Cloudflare Tunnel.

Beispiel:

```text
https://gitea-mcp.example.at/mcp
    -> http://HOME-ASSISTANT-IP:8080/mcp
```

Der Port `8080` sollte nicht direkt am Router freigegeben werden.

## ChatGPT-Kompatibilitätsfix 1.8.0-rch2

Der integrierte HTTP-Adapter auf Port 8080 leitet alle MCP-Anfragen mit unverändertem Authorization-Header an den lokalen offiziellen Gitea-MCP-Server auf 127.0.0.1:8081 weiter. Er ergänzt bei `get_file_contents` das MCP-`structuredContent` und ein `outputSchema`. Dadurch sollen Clients, die reine MCP-Textantworten verwerfen, Dateiinhalte lesen können.

Für größere Dateien stehen beim **selben Tool** die optionalen Parameter `start_line`, `end_line` und `max_bytes` bereit. Standardmaximum: 65536 Bytes pro Antwort. Bei abgeschnittenen Ergebnissen liefert `next_start_line` die Fortsetzung. Binärdateien werden in Base64 mit `start_byte` und `next_start_byte` übertragen. Die vollständige Antwort des Upstream-Servers wird vor der Abschnittsbildung intern eingelesen (maximal 16 MiB); dies ist **kein serverseitiges Range-Reading**.

Bestehender Endpunkt, Konfiguration, Tokens und Gitea-Daten bleiben erhalten. Der Proxy schreibt keine Tokens oder Datei-Inhalte ins Log. HTTP-Streaming wird transparent weitergegeben und nur für ausgewählte JSON-RPC-Antworten erweitert. Nach dem App-Upgrade den ChatGPT-MCP-Connector erneut verbinden, um die neue Toolschema-Definition abzurufen.

**Einschränkung:** Der Fix behebt eine vermutete Inkompatibilität des Rückgabeformats. Ein vollständiger Ende-zu-Ende-Test mit ChatGPT ist erst möglich, wenn die aktualisierte App installiert und die Verbindung neu hergestellt wurde. Falls ein Fehler auftritt: vorheriges App-Image `1.8.0-rch1` wiederherstellen.


## Binaerdatei-Upload (1.8.0-rch3)

Die bestehende Python-Bridge stellt zusaetzlich die MCP-Tools `upload_binary_file`
(ChatGPT-Datei mit `_meta["openai/fileParams"]`) und `upload_binary_base64`
(Base64-Fallback, maximal 2 MiB) bereit. Der offizielle Gitea-MCP-Server
bleibt auf 1.8.0. `read_only: true` entfernt beide Upload-Tools.

Home Assistant App-Optionen:

```yaml
upload_max_mb: 16
upload_allowed_hosts: ""
```

Das Limit ist auf 1 bis 50 MiB begrenzt. Aus Sicherheitsgruenden ist der
Download per ChatGPT-Datei standardmaessig deaktiviert, bis die **tatsaechlichen**
HTTPS-Dateihosts als kommagetrennte Liste freigegeben wurden. Beispiel
(nur verwenden, wenn dieser Host tatsaechlich im Dateiobjekt vorkommt):
`files.oaiusercontent.com`. Datei-URLs werden nicht geloggt.

Alle Uploads erfordern pro Request einen Bearer-Token, der direkt an die
Gitea-Contents-API uebergeben wird. Neue Dateien werden via POST angelegt;
bestehende Dateien nur mit explizit gesetzter aktueller Git-Blob-SHA via PUT
ersetzt. Die Originalbytes bleiben erhalten und eine SHA-256-Pruefsumme
wird zurueckgegeben. Der Bridge-Service speichert keine Datei und keinen Token.

Nach der Installation: App neu starten und den MCP-Connector in ChatGPT
aktualisieren, sodass die neue Tool-Liste abgerufen wird. Eine PDF in einem
privaten Testrepo hochladen, den Gitea-Download pruefen und SHA-256 vergleichen.
Falls ChatGPT diese File-Parameter nicht weiterreicht, bleibt die Base64-
Alternative als Fallback, aber ohne automatische Uebernahme grosser Anhaenge.
Fuer grosse Archive Git LFS oder Objektspeicher bevorzugen.

Rollback: zur vorherigen App-Version `1.8.0-rch2` wechseln. Keine
Migration von Gitea-Daten erforderlich.


## 2026-12-09 – Gitea MCP `1.11.0-rch1` → `1.13.0-rch1`

- Candidate pin `docker.gitea.com/gitea-mcp-server:1.13.0`; official Docker Hub lists AMD64 and ARM64, exact existing registry tag must pass both CI builds. No unpinned fallback.
- Keep wrapper, bridge, structured file reads, binary upload, read-only and bearer forwarding; no local database migration.
- Require CLI/build checks and bridge regressions. Operator: reconnect clients, check `tools/list`, file chunks, invalid bearer, read-only and controlled binary upload with SHA-256.
- Rollback: reinstall `1.11.0-rch1` and reconnect clients.

Source: https://hub.docker.com/r/gitea/gitea-mcp-server/tags


## MCP-Client-Kompatibilität ab Upstream 1.12 / 1.13

Die Upstream-Versionen 1.12 und 1.13 haben Repository-, Branch-, Commit-, Tag- und Release-Operationen zu Werkzeugen mit einem `method`-Parameter zusammengeführt. Die früheren Werkzeugnamen sind nicht mehr als einzelne MCP-Tools registriert; die DeprecatedAliases im Upstream gelten für die CLI-`--tools`-Allowlist und nicht als Zusage, dass alte JSON-RPC-`tools/call`-Namen weiterhin funktionieren. Bei einer alten Client-Toolliste kann deshalb `unknown tool "list_branches"` auftreten, obwohl der Server erreichbar ist und z.B. `search_repos` oder `get_file_contents` funktionieren.

| Früherer Aufruf | Aktueller Toolname | method |
|---|---|---|
| list_my_repos | repo_read | list_my_repos |
| list_org_repos | repo_read | list_org_repos |
| list_branches | branch_read | list |
| list_commits | commit_read | list |
| get_commit | commit_read | get |
| list_releases | release_read | list |
| get_latest_release | release_read | get_latest |
| list_tags | tag_read | list |
| create_branch | branch_write | create |
| create_release | release_write | create |
| create_tag | tag_write | create |

**Abnahme nach Aktualisierung:** MCP-Client-Verbindung bzw. Werkzeugliste aktualisieren, eine neue Session öffnen und `get_gitea_mcp_server_version` sowie die aktuelle `tools/list` prüfen. Anschließend die lesenden Aufrufe `repo_read` (method `list_my_repos`) und `branch_read` (method `list`, owner und repo) mit der tatsächlich angemeldeten Identität testen. Bei Read-only-Konfiguration müssen Schreibwerkzeuge weiterhin fehlen. Keine Tokens, privaten Repository-Namen oder Daten in öffentlichen Fehlerberichten veröffentlichen.

Solange der Client nur veraltete Einzelwerkzeuge anbietet, kann eine gezielte `search_repos`-Suche und `get_dir_contents`/`get_file_contents` als eingeschränkter Lesefallback dienen; dies ersetzt keine vollständige Repo-/Branch-Inventur. Kein Downgrade, keine neue Kompatibilitäts-Bridge und keine erweiterten Token-Rechte allein aufgrund eines veralteten Client-Schemas. Falls der Fehler mit einer frischen `tools/list` weiterhin auftritt, die vom Client registrierte Tool-Liste mit der laufenden Serverliste vergleichen.

Upstream-Nachweise: [Gitea MCP 1.13.0, Available Tools](https://pkg.go.dev/gitea.com/gitea/gitea-mcp@v1.13.0), [DeprecatedAliases 1.13.0](https://pkg.go.dev/gitea.com/gitea/gitea-mcp@v1.13.0/internal/tool#DeprecatedAliases), [DeprecatedAliases 1.12.0](https://pkg.go.dev/gitea.com/gitea/gitea-mcp@v1.12.0/internal/tool#DeprecatedAliases).
