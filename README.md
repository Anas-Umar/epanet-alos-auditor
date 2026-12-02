# EPANET Elevation & Airlock Risk Auditor

[License: MIT](https://www.google.com/search?q=LICENSE) [Live App](https://www.google.com/search?q=https%3A%2F%2Fepanet-alos-auditor.onrender.com%2F)

An open-source web application and FastAPI service for auditing nodal ground elevations, vertical datum offsets, pipe slope reversals, and airlock risks in pressurized water distribution networks (`.net` and `.inp`) against **12.5 m ALOS PALSAR RTC** and **30 m Copernicus GLO-30** Digital Elevation Models (DEMs).

**Live Web Application:** [https://epanet-alos-auditor.onrender.com/](https://www.google.com/search?q=https%3A%2F%2Fepanet-alos-auditor.onrender.com%2F)

---

## Key Features

* **Native EPANET `.net` & `.inp` Support:** Parses binary Delphi `.net` files (EPANET 2.0 and 2.2) and text `.inp` files directly in the browser, preserving junctions, base demands, demand patterns, reservoirs, tanks, pipes, pipe bend `[VERTICES]`, pumps, pump `[CURVES]`, and valves.
* **Nigeria-Wide Coordinate Reprojection:** Built-in `proj4` definitions for WGS 84 UTM Zones 31N, 32N, and 33N, Minna Datum (EPSG:26331–26333), and WGS 84 Lat/Lon (EPSG:4326).
* **Dual-Source Satellite DEM Auditing:**
  * **ALOS PALSAR 12.5 m (RTC):** On-demand tile discovery and sampling via NASA Earthdata (`earthaccess` + `rasterio`).
  * **Copernicus GLO-30 (30 m):** Instant orthometric Mean Sea Level (MSL) elevation lookup.
  * **Offline GeoTIFF / CSV:** Client-side sampling of local `.tif` DEM tiles or survey `.csv` files.
* **Geoid Datum Alignment:** One-click **Auto-Align Median Offset** computes the ellipsoidal-to-orthometric datum shift across elevated junctions (`>0 m`), eliminating decameter-scale vertical bias (e.g., `+24–25 m` in central Nigeria).
* **Topological Airlock & Slope-Reversal Screening:** Flags **Hidden Airlock Summits**, **Pipe Slope Reversals**, and **Topographic High Points** across connected pipe graphs.
* **Automated `.INP` Correction & Export:** Exports CSV audit reports (`*_risk_report.csv`), `[JUNCTIONS]` text patches (`*_elev_patch.txt`), or complete, ready-to-run EPANET `*_corrected.inp` networks (`Flagged & 0m` or `All Audited Nodes`) while automatically protecting `Tank` nodes to preserve elevated staging heights.

---

## Repository Structure

```text
epanet-alos-auditor/
├── index.html              # Single-page frontend (Leaflet, Chart.js, proj4, GeoTIFF.js)
├── server.py               # FastAPI backend for NASA Earthdata ALOS PALSAR 12.5 m sampling
├── epanet_net_parser.py    # Python Delphi binary parser for EPANET .net files
├── requirements.txt        # Python dependencies
├── render.yaml             # Render deployment blueprint
├── .env.example            # Template for NASA Earthdata credentials
├── LICENSE                 # MIT License
└── README.md               # Documentation
```

---

## Local Installation & Deployment

1. **Clone the repository:**

   ```bash
   git clone https://github.com/Anas-Umar/epanet-alos-auditor.git
   cd epanet-alos-auditor
   ```
2. **Install Python dependencies:**

   ```bash
   pip install -r requirements.txt
   ```
3. **Configure NASA Earthdata credentials:** Copy `.env.example` to `.env` and add your `EARTHDATA_USERNAME` and `EARTHDATA_PASSWORD` (requires a free NASA Earthdata account with ASF Data Access approved).
4. **Run the server:**

   ```bash
   uvicorn server:app --host 0.0.0.0 --port 8000
   ```

   Open `http://localhost:8000` in your browser.

---

## Authors & Citation

* **Anas Umar Aliyu** — ORCID: [0009-0001-6413-0483](https://www.google.com/search?q=https%3A%2F%2Forcid.org%2F0009-0001-6413-0483)
* **Dr. Nuruddeen Muhammad Babangida** — Department of Civil Engineering, Bayero University, Kano, Nigeria (`nmbabangida.civ@buk.edu.ng`)

If you use this software in academic or engineering work, please cite:

> Aliyu, A. U., & Babangida, N. M. (2026). *EPANET Elevation & Airlock Risk Auditor (v1.0.0)*. GitHub / Zenodo. https://github.com/Anas-Umar/epanet-alos-auditor *(replace with Zenodo DOI upon v1.0.0 release)*

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](https://www.google.com/search?q=LICENSE) file for details.