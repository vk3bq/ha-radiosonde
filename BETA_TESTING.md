# Public beta testing — 0.3.0-beta.9

For Auto-RX 1.9.1 MQTT support, verify Telemetry source changes from HTTP (MQTT listening) to MQTT + HTTP on a real frame. Check one marker per serial and continued HTTP task updates. Verify HTTP-only stations still work.

This independent VK3BQ integration is experimental. The primary test case is a running radiosonde_auto_rx receiver and a Home Assistant instance; Horus, ADS-B and a combined map are optional. Do not change your existing decoder installation or expose a receiver to the internet.

## Install

For HA 2026.11 and newer, including 2026.12, try Settings > Marketplace > Add from link, enter `https://github.com/vk3bq/ha-radiosonde`, connect GitHub if prompted, select Integration if asked, then install Balloon Tracker by VK3BQ. Complete the setup flow or restart and add the integration if prompted. Please report whether this installation route works. For older HA with HACS, add the same URL as a custom Integration repository. The manual fallback follows.

1. Make a Home Assistant backup. Prefer a test HA instance; don't remove any working receiver integrations. If you already have the experimental balloon_tracker domain, save the existing folder before replacing it.
2. [Download the main branch ZIP](https://github.com/vk3bq/ha-radiosonde/archive/refs/heads/main.zip), extract it and copy only the `custom_components/balloon_tracker` directory to `/config/custom_components/balloon_tracker` (or your equivalent configuration directory). Verify manifest.json is inside that directory.
3. Restart Home Assistant. Go to Settings > Devices & services > Add integration > Balloon Tracker by VK3BQ.
4. Choose **Radiosonde Auto-RX**. Enter your actual local receiver web URL (for example http://autorx.local:5000). Both read-only endpoints should be reachable from HA. No active sonde is required.
5. Inspect the new device and sensor values. Idle should be zero Live sondes, not a connection error; the map may still show last-heard archived sondes. For a geographic map install Map Feed Card separately; add a manual card using the actual map sensor entity ID (see README). A native markdown table is also provided.
6. Optional: add another config entry for Horus, ADS-B or Combined map. Check aircraft discovery only if you want it. Horus uses a UDP socket; don't bind an existing listener's port.

## Historical reception

Auto-RX and Horus retain last-heard markers for 24 hours, including saved summary positions after HA restart, and expose seven-day history lists. Check that the live counters expire after five and 30 minutes respectively, archived markers are labelled, and aircraft still expire normally. The optional `archive_age = 360` receiver setting provides up to six hours of Auto-RX trails, not a requirement for the 24-hour summary map. Horus trails are bounded and memory-only. Test `dashboard-balloon-history.yaml` and `dashboard-autorx-history.yaml` with actual entity IDs, including an idle receiver and a restart. Thanks Thierry (F4NFR) for the feedback.

## What to report

- HA Core version and installation type (HAOS, Container, etc.); receiver software version and source type.
- Installation and setup success or failure, idle behaviour, live reception, map position/trail and telemetry, disappearance of stale targets.
- Restart and unload behaviour, archive persistence, any errors when the receiver is temporarily unavailable.
- Optional ADS-B: direct endpoint discovery, position and altitude units, combined feed duplicate handling; Horus: UDP receipt and payload expiry.
- If possible test with one receiver only, then add others independently.

Open a [GitHub issue](https://github.com/vk3bq/ha-radiosonde/issues/new) or comment on the beta feedback issue. Include anonymised relevant logs and a reproducible description. Do not include IPs, home coordinates, credentials, private config, or unredacted logs. A report that everything worked is useful too.

## Remove / rollback

Delete only the beta's config entries in Devices & services, remove its folder, and restart HA. If replacing an existing experimental copy, restore its saved folder. Do not delete working private integrations. Restore the HA backup if necessary.

## Status

Synthetic regression tests (22/22), Hassfest and HACS repository validation (10/10) passed for beta.6; beta.7 passed the validation workflow; beta.9 requires fresh validation. Example screenshots are from the development station, not a verified public-beta installation. Actual HA runtime, receiver interoperability, mapping and Marketplace/HACS installation need independent verification. Not an approved HACS default listing. No tagged GitHub release is required for the manual ZIP test.
