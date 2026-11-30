import os
import traceback
import zipfile
from pathlib import Path
from typing import List, Dict, Any

import asf_search as asf
import numpy as np
import rasterio
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from pyproj import Transformer

from epanet_net_parser import parse_epanet_inp, parse_epanet_net

app = FastAPI(title="EPANET ALOS PALSAR 12.5m Elevation Auditor (Nigeria)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

CACHE_DIR = Path(os.getenv("DEM_CACHE_DIR", "/tmp/dem_cache"))
CACHE_DIR.mkdir(parents=True, exist_ok=True)


class NodesAuditRequest(BaseModel):
    filename: str = "network"
    crs: str = "EPSG:32632"
    warn_thresh: float = 0.5
    high_thresh: float = 1.0
    geoid_offset: float = 0.0
    nodes: List[Dict[str, Any]]


def fetch_alos_dem_for_bbox(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> Path:
    ed_user = os.getenv("EARTHDATA_USERNAME", "").strip()
    ed_pass = os.getenv("EARTHDATA_PASSWORD", "").strip()
    token = os.getenv("EARTHDATA_TOKEN", "").strip().strip('"').strip("'")
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not (ed_user and ed_pass) and not token:
        raise HTTPException(
            status_code=400,
            detail="Set EARTHDATA_USERNAME & EARTHDATA_PASSWORD (or EARTHDATA_TOKEN) in Render Environment Variables.",
        )

    wkt = (
        f"POLYGON(({min_lon} {min_lat}, {max_lon} {min_lat}, "
        f"{max_lon} {max_lat}, {min_lon} {max_lat}, {min_lon} {min_lat}))"
    )
    results = asf.geo_search(
        platform=[asf.PLATFORM.ALOS],
        processingLevel=[asf.PRODUCT_TYPE.RTC_HIGH_RES],
        intersectsWith=wkt,
        maxResults=5,
    )
    if not results:
        raise HTTPException(status_code=404, detail="No 12.5m ALOS PALSAR RTC scene found for this area.")

    scene = results[0]
    granule = scene.properties.get("sceneName") or scene.properties.get("fileID") or "alos_scene"
    dem_path = CACHE_DIR / f"{granule}_dem.tif"
    if dem_path.exists():
        return dem_path

    session = asf.ASFSession().auth_with_creds(ed_user, ed_pass) if (ed_user and ed_pass) else asf.ASFSession().auth_with_token(token)
    scene.download(path=str(CACHE_DIR), session=session)

    file_name = scene.properties.get("fileName", "")
    candidates = []
    if file_name and (CACHE_DIR / file_name).exists():
        candidates.append(CACHE_DIR / file_name)
    candidates.extend(sorted(CACHE_DIR.glob(f"{granule}*.zip")))
    if not candidates:
        candidates.extend(sorted(CACHE_DIR.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True))

    for zip_file in candidates:
        with zipfile.ZipFile(zip_file, "r") as zf:
            for member in zf.namelist():
                if member.lower().endswith("_dem.tif") or member.lower().endswith(".dem.tif"):
                    with zf.open(member) as src, open(dem_path, "wb") as dst:
                        dst.write(src.read())
                    try:
                        zip_file.unlink()
                    except OSError:
                        pass
                    return dem_path

    raise HTTPException(status_code=500, detail=f"Downloaded {granule} but *_dem.tif was not found inside archive.")


def sample_nodes_against_alos(nodes: List[Dict[str, Any]], crs: str, warn_thresh: float, high_thresh: float, geoid_offset: float):
    to_wgs84 = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    lons, lats = to_wgs84.transform([n["x"] for n in nodes], [n["y"] for n in nodes])
    for n, lon, lat in zip(nodes, lons, lats):
        n["lon"] = lon
        n["lat"] = lat

    dem_path = fetch_alos_dem_for_bbox(min(lons), min(lats), max(lons), max(lats))

    with rasterio.open(dem_path) as src:
        to_raster = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
        rx, ry = to_raster.transform(lons, lats)
        sampled = list(src.sample(zip(rx, ry)))
        nodata = src.nodata

    for n, val in zip(nodes, sampled):
        v = float(val[0])
        if np.isnan(v) or (nodata is not None and v == nodata) or v < -500:
            n["rawRefElev"] = None
            n["refElev"] = None
            n["delta"] = None
            n["absDelta"] = None
            n["tier"] = "Pending"
        else:
            ref = v - geoid_offset
            delta = n["elev"] - ref
            abs_d = abs(delta)
            n["rawRefElev"] = round(v, 3)
            n["refElev"] = round(ref, 3)
            n["delta"] = round(delta, 3)
            n["absDelta"] = round(abs_d, 3)
            if abs_d >= 2.5:
                n["tier"] = "Critical"
            elif abs_d >= high_thresh:
                n["tier"] = "High"
            elif abs_d >= warn_thresh:
                n["tier"] = "Warning"
            else:
                n["tier"] = "Safe"

    return dem_path.name, nodes


@app.get("/", response_class=HTMLResponse)
def index():
    html_file = Path(__file__).parent / "index.html"
    if html_file.exists():
        return html_file.read_text(encoding="utf-8")
    return "<h1>EPANET ALOS PALSAR Backend Running</h1>"


@app.post("/api/audit-alos")
async def audit_alos(
    file: UploadFile = File(...),
    crs: str = Form("EPSG:32632"),
    warn_thresh: float = Form(0.5),
    high_thresh: float = Form(1.0),
    geoid_offset: float = Form(0.0),
):
    try:
        raw = await file.read()
        net = parse_epanet_net(raw) if file.filename.lower().endswith(".net") else parse_epanet_inp(raw.decode("utf-8", errors="replace"))
        nodes, pipes = net["nodes"], net["pipes"]
        if not nodes:
            raise HTTPException(status_code=400, detail="No nodes with coordinates found in file.")
        dem_name, sampled_nodes = sample_nodes_against_alos(nodes, crs, warn_thresh, high_thresh, geoid_offset)
        return {"filename": file.filename, "dem_tile": dem_name, "crs": crs, "node_count": len(sampled_nodes), "pipe_count": len(pipes), "nodes": sampled_nodes, "pipes": pipes}
    except HTTPException:
        raise
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {str(exc)}"})


@app.post("/api/audit-alos-nodes")
def audit_alos_nodes(req: NodesAuditRequest):
    try:
        if not req.nodes:
            raise HTTPException(status_code=400, detail="No nodes provided.")
        dem_name, sampled_nodes = sample_nodes_against_alos(req.nodes, req.crs, req.warn_thresh, req.high_thresh, req.geoid_offset)
        return {"filename": req.filename, "dem_tile": dem_name, "crs": req.crs, "node_count": len(sampled_nodes), "nodes": sampled_nodes}
    except HTTPException:
        raise
    except Exception as exc:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {str(exc)}"})
