![Version](https://img.shields.io/github/v/release/M4RC-XX/homeassistant_pelican_panel?style=for-the-badge)
![Downloads](https://img.shields.io/github/downloads/M4RC-XX/homeassistant_pelican_panel/total?style=for-the-badge)
![Contributors](https://img.shields.io/github/contributors/M4RC-XX/homeassistant_pelican_panel?style=for-the-badge)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)
<br>
<p align="center">
  <img src="images/logo.svg" width="100" height="100" alt="Pelican Panel Logo">
</p>

# Pelican Panel Integration for Home Assistant

> [!TIP]
> **Deutschsprachige Anleitung:** Eine deutsche Version dieser Dokumentation findest du [weiter unten](#-deutsche-anleitung).

An unofficial Home Assistant integration for the [Pelican Panel](https://pelican.dev/) (and compatible Pterodactyl forks). Monitor your game servers with native Home Assistant units, long-term statistics, binary sensors, power buttons, and console command actions directly from your smart home dashboard.

## ✨ Features

* **Auto-Discovery & Dynamic Updates:** Automatically discovers all accessible servers (with full pagination support and optional admin visibility for all panel servers) and adds newly created servers without restarting Home Assistant.
* **Fast & Efficient API Polling:** Fetches server metadata, Eggs, and allocations in a single paginated call, skips predictable HTTP 409 conflict states, and queries live resource utilization in parallel.
* **Native Home Assistant Sensors & Statistics:**
  * Live metrics with native `DATA_SIZE`, `DURATION`, and `ENUM` device classes plus long-term statistics (`CPU`, `Memory`, `Disk`, `Network In/Out`, `Uptime`, optional `Disk I/O Read/Write`).
  * Diagnostic sensors for `Memory Limit`, `Disk Limit`, `CPU Limit`, `Backup Limit`, `Database Limit`, `Allocations` (including primary address), `Egg`, `Docker Image`, and `Node`.
  * Binary sensors for **Running** state and **Node Maintenance**.
* **Power Controls & Console Commands:**
  * `Start`, `Stop`, `Restart`, and an optional (disabled by default) `Kill` button per server.
  * Home Assistant action `pelican_panel.send_command` to run console commands from automations or scripts.
* **Modern Configuration Experience:**
  * Validated setup flow with optional self-signed SSL toggle.
  * **Options Flow** to adjust polling interval (20–3600s), server filter (`default`, `owner`, `admin-all`), and SSL verification.
  * **Re-authentication & Reconfiguration** flows to rotate API keys or change the Panel URL without losing entities or history.
  * Full **English & German** translations, redacted diagnostics, and bundled local brand icons (Home Assistant 2026.3+).

---

## 🔄 Seamless Upgrade from v1.x

Updating from v1.0.x works automatically via HACS **without deleting or re-configuring the integration**:
* Your existing configuration (`panel_url` and `api_key`), devices, and entity IDs remain intact.
* Existing sensors keep their exact `unique_id`s, so dashboards and automations continue to work.
* Note: `Uptime`, `Memory Limit`, and `Disk Limit` now report native numeric Home Assistant durations/data sizes instead of formatted text strings, enabling proper graphs, unit conversions, and numeric automations.

---

## 🛠️ Prerequisites

To use this integration, you need to generate a **Client API Key** in your Pelican Panel:

1. Log in to your Pelican Panel (User Dashboard, **not** the Admin Control Panel).
2. Click on your account name and navigate to **Profile > API Keys**.
3. Create a new API Key.
4. **Important:** Copy the key from the **toast notification in the top right corner** immediately. It will only be shown once! *(Client API keys usually start with `pacc_`.)*

---

## 📦 Installation via [HACS](https://hacs.xyz/)

<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=M4RC-XX&repository=homeassistant_pelican_panel&category=integration" target="_blank"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store." /></a>

1. Open Home Assistant and navigate to **HACS**.
2. Click the three dots in the top right corner and select **Custom repositories**.
3. Paste the URL of this repository and select **Integration** as the category.
4. Search for **Pelican Panel** in HACS and click **Download**.
5. **Restart** Home Assistant.

---

## ⚙️ Configuration & Usage

1. Go to **Settings -> Devices & Services**.
2. Click **Add Integration** and search for **Pelican Panel**.
3. Enter your **Panel URL** (e.g., `https://panel.example.com`) and your **Client API Key**.
4. Click Submit. Your servers will automatically appear as devices (including a direct link to the server in your Pelican Panel).
5. Click **Configure** on the integration card at any time to adjust the polling interval, server visibility (`admin-all` for admins), or SSL verification.

### Example: Sending a Console Command via Automation

```yaml
action: pelican_panel.send_command
data:
  device_id: <your_pelican_server_device_id>
  command: "say Server restarting in 5 minutes!"
```

---

## 🇩🇪 Deutsche Anleitung

### Voraussetzungen
Du benötigst einen **Client API Key**. Logge dich in dein Pelican Panel ein (normale Nutzeransicht, nicht der Admin-Bereich). Navigiere zu **Profil > API Keys** und erstelle einen neuen Schlüssel.
**Wichtig:** Kopiere den Schlüssel sofort aus der **Toast-Benachrichtigung oben rechts**, da er nur ein einziges Mal angezeigt wird! *(Client API Keys beginnen in der Regel mit `pacc_`.)*

### Installation & Update
* **Neuinstallation:** Füge dieses Repository als „Benutzerdefiniertes Repository“ in HACS (Kategorie: Integration) hinzu, lade es herunter und starte Home Assistant neu.
* **Update von v1.x:** Ein Update über HACS ist **ohne Datenverlust** möglich – bestehende Konfigurationen, Geräte und Entitäts-IDs bleiben erhalten.

### Einrichtung & Optionen
1. Gehe auf **Einstellungen -> Geräte & Dienste** und klicke auf **Integration hinzufügen**.
2. Suche nach **Pelican Panel**, trage deine **Panel URL** (z. B. `https://panel.deinedomain.de`) sowie deinen **Client API Key** ein und bestätige.
3. Über **Konfigurieren** kannst du jederzeit das Abfrageintervall (mind. 20 s), die Server-Auswahl (inkl. *Alle Panel-Server* für Admins) und die SSL-Prüfung anpassen.
4. Über **Neu konfigurieren** lassen sich URL oder API Key aktualisieren, ohne die Integration neu anlegen zu müssen.

---

## 📝 License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

*Disclaimer: This project is not affiliated with or endorsed by Pelican Panel or Pterodactyl.*
