# App- und Integrationsbranding

Stand: 10.12.2026. Die Bilder dienen der eindeutigen Identifikation der
Apps und der Integration in Home Assistant. Sie sind unabhängig von der
Runtime-Version. Dieses Repository ist kein offizieller Hersteller-Store.

| Komponente | Icon | Logo | Kurzbeschreibung |
|---|---|---|---|
| Gitea | ![Gitea icon](../gitea/icon.png) | ![Gitea logo](../gitea/logo.png) | Git, Issues, Pull Requests, SSH, Actions |
| Gitea MCP | ![Gitea MCP icon](../gitea_mcp/icon.png) | ![Gitea MCP logo](../gitea_mcp/logo.png) | MCP/Streamable HTTP, strukturierte Dateien, Upload, Read-only |
| Gitea Runner | ![Gitea Runner icon](../gitea_runner/icon.png) | ![Gitea Runner logo](../gitea_runner/logo.png) | Vertrauenswürdige Host-Mode-Actions, Git, Python, Node.js |
| Vaultwarden | ![Vaultwarden icon](../vaultwarden/icon.png) | ![Vaultwarden logo](../vaultwarden/logo.png) | Bitwarden-kompatibler Passwortmanager |
| Cloudflared Origin Auth | ![Cloudflared Origin Auth icon](../cloudflared_auth/icon.png) | ![Cloudflared Origin Auth logo](../cloudflared_auth/logo.png) | Tunnel, lokaler Basic-/Bearer-Zugriffsschutz |
| Local EMS | ![Local EMS icon](../custom_components/local_ems/brand/icon.png) | ![Local EMS logo](../custom_components/local_ems/brand/logo.png) | Lokales Energiemonitoring, Viertelstundenprognose, Monatsspitze, Energiefluss; keine aktive Gerätesteuerung |

## Bildherkunft und Gestaltung

- **Gitea:** Original-Tassenmarke aus
  [AlexBelgium Gitea](https://github.com/alexbelgium/hassio-addons/blob/master/gitea/icon.png),
  Quellblob `02122b9ad725522371256cf107c4adc5ed113e87`.
  Die MCP- und Runner-Verpackungen ergänzen getrennte Verbindungs- bzw.
  Ausführungssymbole.
- **Cloudflared:** Original-Wolkenmarke aus
  [App 7.0.23](https://github.com/homeassistant-apps/app-cloudflared/blob/v7.0.23/cloudflared/icon.png),
  Quellblob `f5b0f7e85b88e704c1610ea6ad0b43b8ee5e9744`.
  Ein Schloss unterscheidet den lokalen Auth-Wrapper; es ist keine Aussage
  über die Zertifikatsprüfung eines konkreten Origins.
- **Vaultwarden:** Originalmarke und Wortlogo aus
  [Home Assistant Community Apps](https://github.com/hassio-addons/app-vaultwarden/tree/main/vaultwarden),
  Quellblobs `ea72639319b26636c41ee4189982048941a059ef` (Icon) und
  `7e0b01b35461fb38b3ac51a97ea79a1898904c00` (Logo).
  Die beschädigten lokalen PNGs wurden ersetzt.
- **Local EMS:** Eigenständige Blitz-/Leistungsanzeige, keine
  Home-Assistant-Originalmarke. Das beschädigte bisherige Icon wurde ersetzt.

Die Originalmarken wurden proportional skaliert und auf eine gemeinsame
helle Kartenfläche gesetzt, sodass dunkle Marken auch im Dark Mode
erkennbar bleiben. Die ergänzenden Namen und Funktionssymbole gehören
zur lokalen App-Darstellung, nicht zu einem offiziellen Herstellerlogo.
Markenrechte verbleiben bei den jeweiligen Inhabern; die Darstellung
impliziert keine Partnerschaft oder Freigabe. Weitere Hinweise:
[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Dateiformate und Prüfung

- Apps: `icon.png` (128 × 128 px), `logo.png` (250 × 100 px);
  separate `README.md` als Store-Einführung und `DOCS.md` als Betriebsdokumentation.
- Local EMS: `brand/icon.png` (256 × 256 px),
  `brand/icon@2x.png` (512 × 512 px), `brand/logo.png` (512 × 192 px).
  Lokale Markenbilder werden seit HA 2026.3 unterstützt; ältere
  HA-Versionen können ein generisches Symbol anzeigen.
- Alle neuen PNGs sind RGBA8, verlustfrei und nicht interlaced.
  Das Release-Gate prüft PNG-Signatur, Chunk-Grenzen, CRCs, vollständige
  zlib-Dekompression, Scanline-Länge, Format und Sollabmessungen sowie
  eindeutige App-Icons. Der Validator benötigt keine Fremdbibliothek.
- App-Store-Texte sind versionsunabhängig in `config.yaml` gehalten;
  der EMS-Einrichtungsdialog verwendet `strings.json` und die deutschen
  und englischen Übersetzungen. Die HA-Manifeststruktur, Domains, Slugs,
  Versionsnummern und Berechtigungen bleiben unverändert.

Referenzen: [HA App presentation](https://developers.home-assistant.io/docs/apps/presentation/),
[HA Brands](https://github.com/home-assistant/brands).

## GitHub-Repository-Metadaten (Admin-Schritt)

GitHub About/Topics sind getrennte Repository-Einstellungen, nicht Teil
eines Git-Commits. Die Beschreibung und Topics fehlten bei der Prüfung.
Der aktuelle API-Zugang kann diese Einstellungen nicht ändern.
Vorschlag für **About → Edit**:

- Description: `Home Assistant OS apps for Gitea, MCP, Actions, Vaultwarden and Cloudflare Tunnel, plus the Local EMS integration.`
- Topics: `home-assistant`, `home-assistant-apps`, `hacs`,
  `gitea`, `mcp`, `gitea-actions`, `vaultwarden`,
  `cloudflare-tunnel`, `energy-management`.

Die gemeinsame Root-README bleibt bis zur geplanten Repository-Trennung
auch die HACS-Projektseite. Die Integration bleibt eine private/custom
HACS-Quelle; Katalogfreigabe und Metadaten-Ausnahmen bleiben unabhängig
vom Branding. Es wird kein neues Runtime-Image veröffentlicht und keine
Installation ausgelöst.
