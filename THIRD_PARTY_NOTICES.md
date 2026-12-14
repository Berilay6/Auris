# Third-Party Notices

This file records third-party data and software attributions required by AURIS (HLD §3.5.4).

---

## OpenStreetMap Data (ODbL 1.0)

Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, made available under the **Open Database License (ODbL) v1.0**:
<https://opendatacommons.org/licenses/odbl/1-0/>

- **Used in:** `auris-data/base_network/` (`midtown_east.osm` road network extract and the derived SUMO network `base.net.xml`, documented in `auris-data/base_network/manifest.json`) and `frontend/public/data/midtown_east.osm`.
- **Source & retrieval:** Downloaded via the Overpass API (`osmnx`) at the pinned snapshot timestamp configured in `config/pilot_region.yaml` during offline setup (`python -m auris.cli.bootstrap_network`).
- **Share-alike notice:** Any public redistribution or adaptation of the OpenStreetMap extract or derived database artifacts remains subject to the terms of the ODbL 1.0.
