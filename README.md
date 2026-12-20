# Balloon Tracker by VK3BQ

**Public testing beta 0.3.0-beta.11 — experimental; not an official Project Horus integration or an approved HACS default listing.**

**Beta testers wanted:** start with [testing instructions](BETA_TESTING.md). Auto-RX-only stations are especially welcome.

A Home Assistant integration primarily for local weather radiosonde tracking with radiosonde_auto_rx. Horus amateur high-altitude balloon reception and local ADS-B aircraft tracking are optional extensions. All three receiver types are independently configurable; none requires another. No cloud upload, SDR control or household-specific dependencies.

## Auto-RX 1.9.1 MQTT support

Beta 10 fixes an edge case where expired MQTT cache entries could block new sondes during an HTTP polling outage. MQTT cache entries are now reclaimed on message reception as well as during normal HTTP merges. No receiver configuration changes are required.

Beta 9 introduced live MQTT updates to existing Auto-RX maps and sensors. Keep your current dashboard, receiver URL and local HTTP access. HTTP still supplies task status and tracks every 15 seconds. No extra broker login is stored here.

1. Connect Home Assistant's MQTT integration to the same broker as Auto-RX. Use a trusted broker with publish access limited to your receivers.
2. In Auto-RX 1.9.1 enable MQTT, use a unique uploader callsign and keep the default topic prefix `sonde/`. Restart Auto-RX after changing its settings.
3. Update Balloon Tracker through Marketplace and restart HA Core. Reload the Auto-RX entry if you later change MQTT settings or callsign.
4. Look for **Telemetry source**. **HTTP** means polling alone. **HTTP (MQTT listening)** means the subscription is registered, not proof of an active broker connection. **MQTT + HTTP** means a matching fresh frame arrived within the last minute.

The integration reads the callsign and MQTT enable flag from the local receiver at setup. The default subscription is `sonde/+`. Custom prefixes are not supported in this beta. Retained messages, mismatched callsigns and stale frames are ignored. MQTT updates are grouped over three seconds. Map publication normally waits at least nine seconds between updates. HTTP remains required and continues to work without MQTT. No raw MQTT payloads are added to HA storage. Normal entity changes may be recorded. No flight history migration is required.

## Example dashboard screenshots

These are real, cropped captures of the VK3BQ development station running the earlier local integrations with Map Feed Card. They demonstrate the intended display and available data, not an independent installation test of this public beta. The household sidebar and payload identifiers/reception times have been excluded or redacted.

### Radiosonde reception history

![Flight summary cards showing highest received altitude, greatest ground range, best SNR and two redacted flight summaries](docs/screenshots/balloon-history.png)

### Optional aircraft overlay

![Regional aircraft radar with altitude colours, tracks, aircraft list and weather/amateur balloon layer controls](docs/screenshots/rf-radar.png)

The aircraft example shows live local aircraft traffic; there were no active balloon markers in this capture. The geographic map requires Map Feed Card. The history example uses locally configured dashboard cards; the public integration exposes the flight summary attributes for use in similar cards.

## Which setup is right for you?

| Your receiving station | Configure |
| --- | --- |
| Weather radiosondes only (typical) | Auto-RX only |
| Amateur high-altitude balloons only | Horus only |
| Aircraft only | Local ADS-B only |
| Weather and amateur balloons | Auto-RX + Horus |
| Enthusiast station tracking all three | Auto-RX + Horus + ADS-B |

Start with one receiver entry. Add other entries whenever you want; the integration does not prompt for unused receivers, start a UDP listener or poll an aircraft endpoint unless the corresponding entry is configured. A combined map entry is optional, useful when you want to show several sources together or discover existing compatible HA feeds. No combined map is necessary for a single receiver. Native telemetry sensors work without extra HACS frontend packages.

## Features

- Radiosonde Auto-RX 1.9.0 and 1.9.1: local HTTP polling of `/get_telemetry_archive` and `/get_task_list` every 15 seconds.
- Horus: read-only IPv4 UDP `PAYLOAD_SUMMARY` reception, filtered by sender IP (default port 55672).
- Multiple payloads, colour-coded markers and recent tracks, optional telemetry, horizontal range from HA home, and bounded local reception summaries (250 records / 365 days per entry; rolling seven-day list).
- Map Feed v1 sensor output; optional Map Feed Card and optional auto-entities can combine compatible aircraft feeds without requiring any aircraft integration. No automatic network scanning. Optional local ADS-B support reads standard aircraft.json directly, without a separate aircraft integration.
- Native sensors and dashboard table work without additional frontend packages. Latest telemetry sensors may alternate between different payloads; do not treat their time series as a single flight.

## Install the beta

Back up Home Assistant before testing.

**Home Assistant 2026.11 or newer (including 2026.12):** open Settings > Marketplace > Add from link. Enter `https://github.com/vk3bq/ha-radiosonde`, connect GitHub if prompted, and select Integration if asked. Open Balloon Tracker by VK3BQ and select Install. Complete the setup flow, or restart HA and add the integration under Settings > Devices & services if prompted. This custom repository is not in the default catalogue; Marketplace installation and setup have been confirmed on one development HA 2026.12.2 instance; independent testing remains welcome.

**Older HA with HACS:** open HACS > Custom repositories, add the same URL as Integration, download the default branch, restart HA and add the integration.

**Manual fallback:** download the [repository ZIP](https://github.com/vk3bq/ha-radiosonde/archive/refs/heads/main.zip), extract and copy only `custom_components/balloon_tracker` into your HA configuration directory, then restart HA.

Choose the receiver type you actually have (Auto-RX is the primary use case). Finish its configuration and stop there if that is all you need. To add another receiver or the combined map later, select Add hub for Balloon Tracker (called Add entry in older interfaces). Each entry is independent.

- Auto-RX: enter the receiver's local HTTP(S) base URL, e.g. `http://autorx.local:5000` (replace with your actual receiver address). Both read-only endpoints must respond. Idle receivers can be configured without an active flight.
- Horus: enter the actual sender IPv4 address and UDP port from the uploader configuration. HA must be able to receive the broadcast; check VLANs, firewall and container networking. Only one listener can bind a port; use a different configured summary port if testing beside an existing listener. No active flight required.
- ADS-B (optional): select **Local ADS-B aircraft** and enter your readsb, dump1090-fa or tar1090 web URL (for example, `http://receiver.local/tar1090`), or the exact `aircraft.json` URL. The integration checks common endpoint paths on that host only. A healthy idle receiver with an empty aircraft list is valid. Aircraft are refreshed every 10 seconds; stale positions are excluded after 60 seconds. A stale receiver document or HTTP failure makes only the aircraft source unavailable. Tracks are kept in memory for up to 15 minutes, 120 points per target, 300 targets maximum. Altitude and speed are converted from feet and knots; barometric altitude is preferred, geometric altitude is a fallback. Ground is not treated as zero altitude. MLAT and other receiver-provided position sources are labelled when available.

Use only on a trusted LAN. UDP is unauthenticated; never forward the port to the internet. Do not expose receiver HTTP endpoints. Receiver configuration and flight summaries stay local. No credentials are required.

## Optional combined map and automatic discovery

Add another Balloon Tracker config entry and select **Combined map (automatic feed discovery)**. Check **Automatically include compatible aircraft feeds** to include aircraft. Existing Map Feed v1 balloon sensors are picked up automatically, and aircraft are included when enabled (including other integrations and the built-in ADS-B receiver). The combined sensor refreshes every ten seconds; newly available compatible feeds are found without restart. No network scanning, no mandatory aircraft integration, no cloud requests. If no aircraft feed exists, the map still shows balloons. Add the optional local ADS-B receiver entry if you want to find common aircraft.json endpoints on a specific host. The combined map deduplicates aircraft with matching `aircraft:<hex>` IDs, preferring the newest position, and excludes its own output to avoid loops. Other identifier formats may still duplicate aircraft. Aircraft older than two minutes and other balloon feeds older than thirty minutes are excluded; this integration's Auto-RX and Horus maps retain last-heard positions for 24 hours. Source integrations can apply shorter cutoffs. Changing the checkbox currently requires removing and recreating only the combined map config entry. Existing receiver entries remain intact.

## Dashboard

Native display: add the generated count and telemetry sensors to a standard Entities card. See `dashboard-native.yaml` for a simple payload table using the map feed data. Replace example IDs with your actual entity IDs. No extra dashboard package is required for this table. See `dashboard-autorx-history.yaml` for an optional rolling seven-day Auto-RX reception history with links, observed maxima and last Maidenhead locator, inspired by F4NFR. See `dashboard-balloon-history.yaml` for a single native weekly table covering both Auto-RX and Horus, or either alone.

For a single combined geographic map, use `dashboard-combined.yaml` with the combined map entity. For geographic mapping and tracks, install [Map Feed Card](https://github.com/jesmak/map-feed-card) separately. See `dashboard-example.yaml` for optional discovery using [auto-entities](https://github.com/thomasloven/lovelace-auto-entities); it selects available air map feeds including compatible aircraft feeds, if already installed. Alternatively use a manual Map Feed Card and select the radiosonde and Horus map sensors. The built-in ADS-B source emits Map Feed v1 automatically. Other compatible air feeds may also be displayed; avoid selecting both an external feed and the built-in source for the same receiver, as cross-feed deduplication is not implemented. There is no bundled ADS-B decoder. Geographic mapping without Map Feed Card is not yet implemented.

## Operation and limitations

Auto-RX live telemetry expires after five minutes and Horus live telemetry after 30 minutes. Both retain labelled last-heard map positions for 24 hours using compact local flight summaries, including after an HA restart when summaries were saved. Auto-RX trails (up to 600 points) are available while the receiver supplies recent data, up to six hours; optionally set `archive_age = 360` minutes in its existing `station.cfg` setting and restart Auto-RX. There is no need to increase the receiver archive to 24 hours. Horus trails are memory-only, capped at 360 points per payload and 100 payloads, sampled at most every 15 seconds plus the latest endpoint. After restart, summary-only markers have no track. The history list covers the last seven days by last reception, up to 250 stored records per entry. Existing bounded storage (250 records / 365 days) is unchanged; older records are not newly deleted just to shorten the dashboard list. Large map and flight attributes are excluded from Recorder. No raw packet archive or additional database. Thanks to Thierry (F4NFR) for inspiring the historical reception display. Idle is not an error; an HTTP failure is unavailable. Horus silence is not proof of receiver failure. SNR and maximum altitude/range are observed values, not guaranteed flight maxima. Archives are summaries, not complete flight replay or atmospheric profiles. Horus uses reception time and starts a new summary for a reused callsign after 24 hours. Missing and implausible telemetry is omitted. Archive saves are throttled; a sudden outage may lose recent updates.

### Upgrading from earlier local integrations

After a clean installation, Home Assistant may generate different entity IDs based on device and area names. Update existing dashboard cards, templates and automations to reference the actual new entities shown in Settings > Devices & services. Refresh the browser after saving dashboard changes; a restart is not needed for dashboard-only edits. Back up before removing legacy integrations, and avoid conflicting UDP listeners.

The previous `vk3bq_autorx` and `vk3bq_horus` local integrations and their archives are not modified or migrated. Remove this beta's config entries before removing its folder and restarting. Do not delete your existing receiver integrations merely to test this beta.

## Testing and support

Pure Python telemetry tests and syntax validation are provided; real HA setup/unload, actual UDP reception, ADS-B/Auto-RX HTTP schema compatibility, optional card rendering and HACS installation must be checked before a stable release. Automated Python tests (22/22), Hassfest and HACS repository validation (10/10) passed on beta.6; beta.7 also passed the validation workflow. Beta.8 adds weekly history, restart and expiry regression tests; fresh CI and broader live HA validation are required. On 12 December 2026, the development station confirmed Marketplace update, all four hubs loading, live Auto-RX and ADS-B data and a combined map count matching the two feeds. Horus setup loaded but live UDP reception and long-duration retention remain unverified. Local dashboard and automation references were updated separately; no integration code or version change was needed. Report issues with anonymised example packets and versions; do not post receiver URLs, coordinates, or private logs. See [acknowledgements](ACKNOWLEDGEMENTS.md) for upstream credits and [changelog](CHANGELOG.md) for status.

### Auto-RX reception diagnostics (beta.11)

HTTP health tracks polling. MQTT telemetry health reflects validated station frames.
The last delivery delay includes clock skew. Rate counts accepted frames over 60 seconds
and age becomes unknown after five minutes. Session counters on MQTT telemetry health
reset on integration reload. Reconnects count sampled disconnected-to-connected transitions
when HA exposes broker status. Short disconnects can be missed. A fallback is a
60-second lapse after fresh MQTT while a sonde is still active. RF loss can also cause this.
After initial setup, fresh MQTT can sustain telemetry through HTTP outages.

Flight archive includes HA-local timestamps, first observed altitude and SNR when
available, and RS41 MQTT coverage over the first to last accepted frame numbers.
This includes RF and downtime gaps and excludes unseen flight ends. Older records
cannot recover missing first samples. Probable burst estimates the observed peak
after three falling samples at least 100 m below a peak above 5 km.
Raw HTTP tracks remain at the receiver. The displayed path favours recent motion
and retains endpoints, with peaks computed before simplification.

Optional receiver monitoring uses HA Derivative helpers on cumulative ADC overload,
UDP receive and socket buffer counters. Use a five-minute window, per-minute units
and a one-minute maximum subinterval. Treat negative spikes as possible counter resets.
