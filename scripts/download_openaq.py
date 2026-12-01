"""
Download hourly PM2.5 for 2-3 Almaty stations (2023-01-01 .. 2025-12-31) from OpenAQ API v3.

Source : OpenAQ  https://openaq.org  (API docs: https://docs.openaq.org)
Licence: depends on the original data provider -> saved per station in
         data/raw/openaq_selected_stations.csv (column `licenses`).
Needs a free API key: sign up at https://explore.openaq.org/register , then
copy the key from your account settings page.

Run from the repo root:
    # Windows PowerShell:  $env:OPENAQ_API_KEY="your-key"
    # macOS / Linux:       export OPENAQ_API_KEY="your-key"
    python scripts/download_openaq.py             # auto-picks the 3 best stations
    python scripts/download_openaq.py 8876 12345  # or force specific location IDs

Outputs (all in data/raw/):
    openaq_almaty_locations.json        every PM2.5 location OpenAQ has in Almaty (raw API reply)
    openaq_selected_stations.csv        the stations we used + provider + licence
    openaq_pm25_hourly_loc<ID>_sensor<ID>.csv   one raw hourly file per station
Uses only the Python standard library.
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.openaq.org/v3"
KEY = os.environ.get("OPENAQ_API_KEY", "").strip()
PM25_PARAMETER_ID = 2
# Almaty city bounding box: min lon, min lat, max lon, max lat
ALMATY_BBOX = "76.70,43.10,77.15,43.40"
START, END = "2023-01-01T00:00:00Z", "2026-01-01T00:00:00Z"   # END is exclusive
N_STATIONS = 3
OUT_DIR = os.path.join("data", "raw")


def get(path, params=None, retries=5):
    """GET an OpenAQ endpoint, respecting rate limits (60/min, 2000/hour)."""
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-API-Key": KEY, "Accept": "application/json"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                remaining = r.headers.get("x-ratelimit-remaining")
                body = json.loads(r.read().decode("utf-8"))
            if remaining is not None and remaining.isdigit() and int(remaining) < 3:
                time.sleep(30)
            else:
                time.sleep(1.1)          # stay under 60 requests/minute
            return body
        except urllib.error.HTTPError as e:
            if e.code == 401:
                sys.exit("401 Unauthorized: check OPENAQ_API_KEY.")
            if e.code in (408, 429, 500, 502, 503, 504) and attempt < retries - 1:
                wait = 60 if e.code == 429 else 10 * (attempt + 1)
                print(f"  HTTP {e.code}, waiting {wait}s and retrying...")
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < retries - 1:
                print("  Network timeout, retrying...")
                time.sleep(10 * (attempt + 1))
                continue
            raise


def parse_dt(d):
    if not d or not d.get("utc"):
        return None
    return datetime.fromisoformat(d["utc"].replace("Z", "+00:00"))


def flatten(obj, prefix=""):
    """Turn nested API JSON into flat columns, e.g. period.datetimeFrom.utc."""
    out = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif isinstance(v, list):
            out[key] = json.dumps(v, ensure_ascii=False)
        else:
            out[key] = v
    return out


def find_locations():
    body = get("/locations", {"bbox": ALMATY_BBOX, "parameters_id": PM25_PARAMETER_ID, "limit": 1000})
    with open(os.path.join(OUT_DIR, "openaq_almaty_locations.json"), "w", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False, indent=2)
    return body.get("results", [])


def pm25_sensor(loc):
    for s in loc.get("sensors", []):
        if s.get("parameter", {}).get("id") == PM25_PARAMETER_ID:
            return s
    return None


def overlap_days(loc):
    first, last = parse_dt(loc.get("datetimeFirst")), parse_dt(loc.get("datetimeLast"))
    if not first or not last:
        return 0
    s = max(first, datetime.fromisoformat(START.replace("Z", "+00:00")))
    e = min(last, datetime.fromisoformat(END.replace("Z", "+00:00")))
    return max(0, (e - s).days)


def choose(locations, forced_ids):
    if forced_ids:
        chosen = [l for l in locations if l["id"] in forced_ids]
        missing = set(forced_ids) - {l["id"] for l in chosen}
        for mid in missing:                       # allow IDs outside the bbox too
            chosen += get(f"/locations/{mid}").get("results", [])
        return chosen
    candidates = [l for l in locations if pm25_sensor(l) and not l.get("isMobile")]
    # rank: longest overlap with 2023-2025 first; reference-grade monitors win ties
    candidates.sort(key=lambda l: (overlap_days(l), bool(l.get("isMonitor"))), reverse=True)
    print("\nTop candidates (days of data inside 2023-2025):")
    for l in candidates[:10]:
        print(f"  id={l['id']:<10} {overlap_days(l):>5} days  monitor={l.get('isMonitor')}  "
              f"{l.get('name')}  [{(l.get('provider') or {}).get('name')}]")
    return candidates[:N_STATIONS]


def download_hours(sensor_id):
    """Hourly averages for one sensor, fetched one month at a time (small requests
    avoid server timeouts), all pages."""
    rows = []
    months = []
    for y in (2023, 2024, 2025):
        for m in range(1, 13):
            ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
            months.append((f"{y}-{m:02d}-01T00:00:00Z", f"{ny}-{nm:02d}-01T00:00:00Z"))
    for dfrom, dto in months:
        try:
            rows += fetch_range(sensor_id, dfrom, dto)
        except Exception as e:
            # month too heavy for the server -> try week by week
            print(f"    {dfrom[:7]} failed ({e}); trying week by week...")
            start = datetime.fromisoformat(dfrom.replace("Z", "+00:00"))
            end = datetime.fromisoformat(dto.replace("Z", "+00:00"))
            while start < end:
                stop = min(start + timedelta(days=7), end)
                a, b = start.strftime("%Y-%m-%dT%H:%M:%SZ"), stop.strftime("%Y-%m-%dT%H:%M:%SZ")
                try:
                    rows += fetch_range(sensor_id, a, b)
                except Exception as e2:
                    print(f"    SKIPPED {a[:10]}..{b[:10]} ({e2})")
                    FAILED.append((sensor_id, a, b, str(e2)))
                start = stop
    return rows


FAILED = []   # chunks the server never answered; written to openaq_failed_chunks.csv


def fetch_range(sensor_id, dfrom, dto):
    out, page = [], 1
    while True:
        body = get(f"/sensors/{sensor_id}/hours",
                   {"datetime_from": dfrom, "datetime_to": dto, "limit": 1000, "page": page},
                   retries=3)
        res = body.get("results", [])
        out += [flatten(r) for r in res]
        print(f"    {dfrom[:10]} page {page}: {len(res)} rows")
        if len(res) < 1000:
            return out
        page += 1


def main():
    if not KEY:
        sys.exit("Set the OPENAQ_API_KEY environment variable first (see top of this file).")
    print("download_openaq.py  version 3 (monthly chunks, weekly fallback, skips done stations)")
    os.makedirs(OUT_DIR, exist_ok=True)
    forced = [int(a) for a in sys.argv[1:]]

    locations = find_locations()
    print(f"OpenAQ has {len(locations)} PM2.5 locations in the Almaty bounding box.")
    chosen = choose(locations, forced)
    if not chosen:
        sys.exit("No stations found. Try passing location IDs from explore.openaq.org.")

    meta_rows = []
    for loc in chosen:
        sensor = pm25_sensor(loc)
        if not sensor:
            print(f"Location {loc['id']} has no PM2.5 sensor, skipping.")
            continue
        fname = f"openaq_pm25_hourly_loc{loc['id']}_sensor{sensor['id']}.csv"
        fpath = os.path.join(OUT_DIR, fname)
        if os.path.exists(fpath) and os.path.getsize(fpath) > 0:
            # already downloaded in an earlier run -> don't download again
            with open(fpath, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            print(f"\nAlready have {fname} ({len(rows)} rows), skipping download.")
        else:
            print(f"\nDownloading {loc.get('name')} (location {loc['id']}, sensor {sensor['id']})")
            rows = download_hours(sensor["id"])
        if rows and not (os.path.exists(fpath) and os.path.getsize(fpath) > 0):
            cols = sorted({k for r in rows for k in r})
            with open(os.path.join(OUT_DIR, fname), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=cols)
                w.writeheader()
                w.writerows(rows)
        print(f"  saved {len(rows)} hourly rows -> {fname}")

        coords = loc.get("coordinates") or {}
        meta_rows.append({
            "location_id": loc["id"],
            "sensor_id": sensor["id"],
            "name": loc.get("name"),
            "latitude": coords.get("latitude"),
            "longitude": coords.get("longitude"),
            "provider": (loc.get("provider") or {}).get("name"),
            "owner": (loc.get("owner") or {}).get("name"),
            "is_reference_monitor": loc.get("isMonitor"),
            "first_measurement_utc": (loc.get("datetimeFirst") or {}).get("utc"),
            "last_measurement_utc": (loc.get("datetimeLast") or {}).get("utc"),
            "hourly_rows_2023_2025": len(rows),
            "licenses": "; ".join(
                f"{l.get('name')} ({(l.get('attribution') or {}).get('name')}, "
                f"{(l.get('attribution') or {}).get('url')})"
                for l in (loc.get("licenses") or [])),
            "explore_url": f"https://explore.openaq.org/locations/{loc['id']}",
            "file": fname,
        })

    with open(os.path.join(OUT_DIR, "openaq_selected_stations.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(meta_rows[0].keys()))
        w.writeheader()
        w.writerows(meta_rows)
    if FAILED:
        with open(os.path.join(OUT_DIR, "openaq_failed_chunks.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sensor_id", "datetime_from", "datetime_to", "error"])
            w.writerows(FAILED)
        print(f"\nNOTE: {len(FAILED)} week(s) could not be downloaded -> data/raw/openaq_failed_chunks.csv")
    print(f"\nDone. Downloaded on {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.")
    print("Station list + licences: data/raw/openaq_selected_stations.csv  -> copy into data/raw/README.md")


if __name__ == "__main__":
    main()
