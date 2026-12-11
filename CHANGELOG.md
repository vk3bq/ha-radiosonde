# Changelog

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
