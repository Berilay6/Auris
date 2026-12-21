# Third-party notices

Third-party software and data used by Auris, with their licenses (HLD §3.5.4).

## Software Dependencies

| Name | Version | License | Used for | Where |
|---|---|---|---|---|
| PyYAML | 6.0.3 | MIT | Reading `config/*.yaml` (intervention limits, pilot region config) | `backend/requirements/base.txt`, `backend/requirements/bootstrap.txt` |
| defusedxml | 0.7.1 | PSF-2.0 | Safe streaming XML parsing of SUMO outputs (`edgedata-output.xml`) | `backend/requirements/base.txt` |

---

## OpenStreetMap Data (ODbL 1.0)

Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, made available under the **Open Database License (ODbL) v1.0**:
<https://opendatacommons.org/licenses/odbl/1-0/>

- **Used in:** `auris-data/base_network/` (`midtown_east.osm` road network extract and the derived SUMO network `base.net.xml`, documented in `auris-data/base_network/manifest.json`) and `frontend/public/data/midtown_east.osm`.
- **Source & retrieval:** Downloaded via the Overpass API (`osmnx`) at the pinned snapshot timestamp configured in `config/pilot_region.yaml` during offline setup (`python -m auris.cli.bootstrap_network`).
- **Share-alike notice:** Any public redistribution or adaptation of the OpenStreetMap extract or derived database artifacts remains subject to the terms of the ODbL 1.0.
