# Changelog

## 0.3.0-beta.11

Auto-RX transport diagnostics, MQTT continuity during HTTP failures, RS41 frame coverage, first observations, local times, probable burst and bounded worker-prepared tracks. See README for measurement limits.

## 0.3.0-beta.10
- Reclaim expired MQTT sonde cache entries on new packet reception, even if HTTP polling has failed; prevents the bounded 32-sonde cache from rejecting new flights after earlier entries expire.
- Add regression test covering full cache, expiry, and acceptance of a new sonde without an intervening HTTP merge.
- No changes to MQTT topics, receiver configuration, entity IDs, or persisted flight history.

## 0.3.0-beta.9
- Add Auto-RX 1.9.1 MQTT support for live weather balloon positions and telemetry alongside HTTP polling.
- Match station callsigns, suppress duplicate and retained frames, preserve tracks and existing entity IDs, and add a Telemetry source sensor.
- Keep the current dashboard and rolling archive. No changes required for HTTP-only stations.

## 0.3.0-beta.8
- Auto-RX and Horus retain last-heard positions on the map for 24 hours; saved summaries restore markers after restart without storing raw telemetry or full trails. Aircraft and other external feeds retain previous expiry policies.
- Seven-day rolling reception lists for both balloon types, bounded by the existing 250-record per-entry archive; no storage migration or increased disk retention.
- Horus retains at most 360 in-memory trail points per payload, sampled at most every 15 seconds plus the latest endpoint; live reception still expires after 30 minutes. Auto-RX live reception still expires after five minutes.
- Optional combined native weekly history card, with date/time, observed maxima and Maidenhead locator; thanks Thierry (F4NFR) for the original feedback and dashboard inspiration.
- Regression tests cover restart, weekend history, expiry boundaries, bounded trails and unchanged aircraft behaviour. Live HA/card testing remains required.

## 0.3.0-beta.7
- Auto-RX last-heard map positions and tracks remain visible for up to six hours when available from the receiver; live telemetry still expires after five minutes. Thanks Thierry (F4NFR) for the suggestion and beta feedback.
- Combined map respects the six-hour Auto-RX window without changing Horus or aircraft expiry. Archived markers are labelled and dimmed; a separate Live sondes sensor reports fresh receptions.
- Optional native 24-hour reception history dashboard, inspired by F4NFR, with observed altitude, range, SNR, Maidenhead locators and SondeHub links.
- Receiver archive retention must be configured separately (`archive_age = 360` minutes); integration does not edit Auto-RX settings. Added regression coverage; live HA/card testing remains required.

## 0.3.0-beta.6
- Public tester documentation and original local integration brand icons.
- Manual installation is the recommended test route until HACS installation has been verified.
- No receiver runtime changes since beta.4.

## 0.3.0-beta.5
- Auto-RX-first setup and documentation; Horus, ADS-B and combined map are explicitly optional independent entries.
- Documented single-receiver configurations and incremental setup. No receiver runtime changes.

## 0.3.0-beta.4
- Optional combined map config entry with an aircraft auto-discovery checkbox, using compatible local HA feeds rather than scanning the network.
- Aircraft hex deduplication, stale/self-feed filtering and linked tracks. Six new synthetic tests.
- Correct manifest key ordering for hassfest.

## 0.3.0-beta.3
- Optional local ADS-B source with readsb/dump1090/tar1090 aircraft.json endpoint probing on the user-configured host.
- Independent polling, altitude-banded aircraft markers, bounded trails, freshness checks and unit conversions.
- Eight additional synthetic tests; live HA and receiver testing remains outstanding.

## 0.3.0-beta.2
- Public development baseline from the prior standalone beta.
- VK3BQ maintainer attribution, HACS metadata, upstream acknowledgements, installation and privacy documentation.
- Sensor metadata and Horus altitude map property fixes; basic offline regression tests.
- Native telemetry table and optional map-feed discovery example.
- Still requires HA runtime and real receiver testing. No migration of previous private integration archives.
