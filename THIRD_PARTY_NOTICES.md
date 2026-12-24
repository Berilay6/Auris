# Third-party notices

Third-party software and data used by Auris, with their licenses (HLD §3.5.4).

## Software Dependencies

| Name | Version | License | Used for | Where |
|---|---|---|---|---|
| PyYAML | 6.0.3 | MIT | Reading `config/*.yaml` (intervention limits, pilot region config) | `backend/requirements/base.txt`, `backend/requirements/bootstrap.txt` |
| defusedxml | 0.7.1 | PSF-2.0 | Safe streaming XML parsing of SUMO outputs (`edgedata-output.xml`) | `backend/requirements/base.txt` |
| pyproj | >=3.7,<4 | MIT | Coordinate conversion (SUMO network UTM ↔ WGS84, NY State Plane EPSG:2263 → WGS84 for traffic counts) | `backend/requirements/api.txt` |
| pandas | 3.1.2 | BSD-3-Clause | Cleaning the NYC traffic counts (`auris.demand.cleaning`) | `backend/requirements/api.txt` |

---

## NYC Open Data: Automated Traffic Volume Counts

Traffic counts from the **Automated Traffic Volume Counts** dataset (`7ym2-wayt`) of the New York City Department of Transportation (NYC DOT), published on NYC Open Data: <https://data.cityofnewyork.us/d/7ym2-wayt>

- **Terms:** The dataset is published under the NYC Open Data Law and names no separate license. Use is subject to the City's Terms of Use: <https://www.nyc.gov/home/terms-of-use.page>. The City provides the data "as is", without warranties of any kind, including accuracy and completeness.
- **Used in:** `auris-data/demand/sources/atvc_pilot_raw.csv` (raw counts of the pilot region, downloaded with `scripts/scrum8_explore.py`, not committed) and the derived `auris-data/demand/counts_clean.csv` with `counts_clean.meta.json` (`python -m auris.cli.prepare_demand`).
- **Attribution in the app:** "Traffic counts: NYC Open Data" in the map attribution and the data sources popover.

---

## OpenStreetMap Data (ODbL 1.0)

Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, made available under the **Open Database License (ODbL) v1.0**:
<https://opendatacommons.org/licenses/odbl/1-0/>

- **Used in:** `auris-data/base_network/` (`midtown_east.osm` road network extract and the derived SUMO network `base.net.xml`, documented in `auris-data/base_network/manifest.json`) and `frontend/public/data/midtown_east.osm`.
- **Source & retrieval:** Downloaded via the Overpass API (`osmnx`) at the pinned snapshot timestamp configured in `config/pilot_region.yaml` during offline setup (`python -m auris.cli.bootstrap_network`).
- **Share-alike notice:** Any public redistribution or adaptation of the OpenStreetMap extract or derived database artifacts remains subject to the terms of the ODbL 1.0.
