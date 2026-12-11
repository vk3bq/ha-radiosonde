# Acknowledgements

VK3BQ maintains this independent Home Assistant integration. It is not an official Project Horus, SondeHub or Home Assistant product.

- [Project Horus and Mark Jessop (VK5QI)](https://github.com/projecthorus/radiosonde_auto_rx), and all Auto-RX contributors, for radiosonde decoding and the local receiver interface. The upstream repository is GPL-3.0; its v1.9.0 web interface file identifies itself as MIT. This integration consumes local HTTP responses rather than bundling or modifying that software.
- [rs1729](https://github.com/rs1729/RS), whose radiosonde demodulators underpin Auto-RX.
- [Project Horus / HorusDemodLib contributors](https://github.com/projecthorus/horusdemodlib) (LGPL-2.1 repository), for amateur balloon decoding and the PAYLOAD_SUMMARY protocol. We listen to the JSON messages; we do not distribute the decoder.
- [jesmak and Map Feed Card contributors](https://github.com/jesmak/map-feed-card), for the [Map Feed v1 specification](https://github.com/jesmak/map-feed-card/blob/main/docs/map-feed-format.md) and optional map rendering. The card is installed independently, with its own licences.
- [SondeHub](https://sondehub.org/) and the worldwide balloon receiving community for their work on open telemetry and tracking. This beta does not query or redistribute SondeHub data.
- [Home Assistant](https://www.home-assistant.io/) and [HACS](https://www.hacs.xyz/) contributors, and [auto-entities](https://github.com/thomasloven/lovelace-auto-entities) for optional dashboard discovery.

- [wiedehopf and readsb contributors](https://github.com/wiedehopf/readsb), [tar1090](https://github.com/wiedehopf/tar1090), [FlightAware dump1090](https://github.com/flightaware/dump1090), and the original dump1090 developers for the local aircraft JSON interface. This adapter consumes their documented HTTP output; none of their decoder or frontend code is bundled.

- Thierry (F4NFR), for public beta feedback, the six-hour Auto-RX map/archive retention suggestion, and inspiration for a 24-hour reception summary with SondeHub links and Maidenhead locators.

No upstream decoder or frontend library is bundled. Upstream projects retain their own copyrights and licences. The integration code is offered under the repository MIT licence. Please report any missing attribution or licensing concern via the issue tracker.
