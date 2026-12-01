# Raw data — sources and licences

Raw files are saved exactly as the APIs returned them (only flattened from JSON to CSV). **Do not edit files in this folder.** All cleaning happens later in the pipeline.

| File | What it is | Source | Licence |
|---|---|---|---|
| `openaq_pm25_hourly_loc<ID>_sensor<ID>.csv` | Hourly mean PM2.5 (µg/m³), one file per station, 2023-01-01 → 2025-12-31 (UTC) | OpenAQ API v3, `/v3/sensors/{id}/hours` | Per station, set by the original provider. See `openaq_selected_stations.csv` and the table below |
| `openaq_selected_stations.csv` | The stations used: ID, name, coordinates, provider, owner, reference-grade or not, licence | OpenAQ API v3, `/v3/locations` | same as above |
| `openaq_almaty_locations.json` | Full list of OpenAQ PM2.5 locations in Almaty (used to pick stations) | OpenAQ API v3, `/v3/locations?bbox=76.70,43.10,77.15,43.40&parameters_id=2` | same as above |
| `openmeteo_almaty_hourly_2023_2025.csv` | Hourly temperature (2 m, °C), relative humidity (2 m, %), wind speed (10 m, m/s), precipitation (mm), point 43.2389 N, 76.8897 E, UTC | Open-Meteo Historical Weather API (ERA5 / ECMWF reanalysis) | **CC BY 4.0** |

**Downloaded on:** 2026-12-01 **by:** Amina
**Scripts:** `scripts/download_openaq.py`, `scripts/download_weather.py` (anyone can re-run them to get the same files)

## Stations used

| Location ID | Name | Provider | Type | Hourly rows 2023–2025 | Licence | Link |
|---|---|---|---|---|---|---|
| 8876 | Almaty | AirNow | Reference-grade monitor (government) | 23,235 (~88% of all hours) | US Public Domain | https://explore.openaq.org/locations/8876 |
| 2812649 | Shamiyeva St. | Clarity | Low-cost sensor | 10,786 (~41%) | CC0 1.0 (public domain) | https://explore.openaq.org/locations/2812649 |
| 2812565 | Kokzhiyek-63 | Clarity | Low-cost sensor | 10,786 (~41%) | CC0 1.0 (public domain) | https://explore.openaq.org/locations/2812565 |

Stations were chosen automatically by `download_openaq.py`: all non-mobile PM2.5 locations in the Almaty bounding box were ranked by how many days of data they have inside 2023–2025, and the top 3 were kept.

**Licences:** both licences allow free use and sharing, including putting the data on GitHub. CC0 and US Public Domain don't require attribution, but we credit OpenAQ, AirNow and Clarity anyway as good practice.

**Coverage note:** only the AirNow station covers the whole period. The two Clarity sensors cover roughly the last ~15 months (about 41% of hours), so analyses over the full 2023–2025 period rely on station 8876. Comparisons between stations should use the overlapping period only.

## Source links

**OpenAQ**
- Website: https://openaq.org · Explorer: https://explore.openaq.org
- API docs: https://docs.openaq.org (hourly averages: https://docs.openaq.org/resources/measurements)
- Terms of use: https://docs.openaq.org/about/terms
- Licence note: OpenAQ aggregates data from governments and other providers, and each provider sets its own licence. OpenAQ asks users to credit the original source as well as OpenAQ. Free for non-commercial use.

**Open-Meteo**
- Historical Weather API: https://open-meteo.com/en/docs/historical-weather-api
- Licence page: https://open-meteo.com/en/licence
- Exact request: `https://archive-api.open-meteo.com/v1/archive?latitude=43.2389&longitude=76.8897&start_date=2023-01-01&end_date=2025-12-31&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation&wind_speed_unit=ms&timezone=GMT&format=csv`
- Licence: data under **CC BY 4.0** (free to use and share with attribution). Required credit: "Weather data by Open-Meteo.com".
- Citation: Zippenfenig, P. (2023). *Open-Meteo.com Weather API* [Computer software]. Zenodo. https://doi.org/10.5281/ZENODO.7970649

## How to credit (put in the report / slides)
> PM2.5 data: OpenAQ (openaq.org), originally from AirNow (U.S. government) and Clarity. Weather data by Open-Meteo.com (CC BY 4.0).

## Why these sources (talking points for the defence)
1. **OpenAQ** is the largest open, free archive of air-quality data. It collects official and sensor data into one format with one API, so we didn't have to scrape several different Kazakh websites.
2. It gives **hourly averages** for **2023–2025** in Almaty, which is enough for three full winter heating seasons, when Almaty's smog is worst.
3. Every station comes with **provider, owner, coordinates and licence**, so we can show where each number came from. We preferred **reference-grade** stations (e.g. the AirNow monitor) and stations with the **longest data coverage** in 2023–2025. Low-cost sensors are cheaper and less accurate, and we keep that in mind as a limitation.
4. **Open-Meteo** is free and needs no key. It is under an open licence (CC BY 4.0) and gives **hourly** weather, so it matches our PM2.5 data hour by hour. It is built on **ERA5 reanalysis** (ECMWF), a standard scientific dataset.
5. The weather variables were chosen because they drive pollution: **low wind** and **cold temperatures** (temperature inversions plus coal heating) trap PM2.5 in Almaty's mountain basin, **precipitation** washes particles out, and **humidity** affects particle growth and sensor readings.
6. **Both datasets are in UTC**, so they can be joined on the timestamp without time-zone errors. This matters because Kazakhstan changed its time zone in March 2024.
7. **Reproducible:** the download scripts are in the repo, so anyone can re-download the same raw data.

**Limitations to mention:** only one station (AirNow) covers all three years, while the two Clarity sensors cover about the last 15 months. Stations go offline sometimes, so there are gaps. Low-cost sensors overestimate PM2.5 in high humidity. Weather is one grid point for the whole city, not a measurement at each station.
