"""
Download hourly weather for Almaty (2023-01-01 .. 2025-12-31) from Open-Meteo.

Source : Open-Meteo Historical Weather API  https://open-meteo.com/en/docs/historical-weather-api
Licence: CC BY 4.0  https://open-meteo.com/en/licence
No API key needed. Uses only the Python standard library.

Run from the repo root:
    python scripts/download_weather.py
Output:
    data/raw/openmeteo_almaty_hourly_2023_2025.csv
"""
import os
import urllib.parse
import urllib.request

LAT, LON = 43.2389, 76.8897          # Almaty city centre
START, END = "2023-01-01", "2025-12-31"
OUT_DIR = os.path.join("data", "raw")
OUT_FILE = os.path.join(OUT_DIR, "openmeteo_almaty_hourly_2023_2025.csv")

params = {
    "latitude": LAT,
    "longitude": LON,
    "start_date": START,
    "end_date": END,
    "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation",
    "wind_speed_unit": "ms",          # m/s instead of default km/h
    "timezone": "GMT",                # UTC, so it joins cleanly with OpenAQ's UTC timestamps
    "format": "csv",
}
url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Requesting:", url)
    req = urllib.request.Request(url, headers={"User-Agent": "almaty-pm25-student-project"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(OUT_FILE, "wb") as f:
        f.write(data)
    # quick sanity check
    lines = data.decode("utf-8").splitlines()
    print(f"Saved {OUT_FILE}  ({len(lines)} lines, {len(data)/1e6:.1f} MB)")
    print("First lines:")
    for line in lines[:6]:
        print("  ", line)
    print("\nRequest URL (put this in data/raw/README.md):\n", url)


if __name__ == "__main__":
    main()
