# EPANET 12.5m ALOS PALSAR Backend (Nigeria)

Automatically fetches **12.5m ALOS PALSAR RTC** `.dem.tif` tiles from NASA/ASF Earthdata for any EPANET `.net` or `.inp` network in Nigeria (`EPSG:32631`, `32632`, `32633`, Minna belts, or `EPSG:4326`), samples every node, and flags elevation discrepancies and airlock risks.

## Quick Start

1. **Install dependencies (Python 3.10+):**
   ```bash
   pip install -r requirements.txt
   ```
2. **Add your free NASA Earthdata Bearer Token:**
   - Sign in at https://urs.earthdata.nasa.gov/profile -> **Generate Token**
   - Copy `.env.example` to `.env` and paste your token:
     ```bash
     cp .env.example .env
     ```
3. **Run the server:**
   ```bash
   export $(cat .env | xargs)
   uvicorn server:app --reload --port 8000
   ```
4. Open `http://localhost:8000` (or `POST` any `.net` / `.inp` file to `http://localhost:8000/api/audit-alos`).
