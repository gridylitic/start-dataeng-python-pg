"""The whole pipeline, one command: python pipeline.py

Extract daily weather for four cities from the Open-Meteo public API (free,
keyless, no account), load it raw into a staging table, then run one SQL
step that casts and cleans it into the typed target table. Every run
truncates and reloads both tables on purpose: simple, repeatable,
idempotent. Your track builds everything else on exactly this loop."""
import os
import sys

import psycopg
import requests

# The default matches the README's Docker command exactly, so the local path
# needs no setup at all. Point at any other PostgreSQL by setting DB_URL -
# the environment always wins, and nothing secret lives in this repository.
DB_URL = os.environ.get(
    "DB_URL", "postgresql://start:change-me@localhost:5432/start")

CITIES = {
    "Pune": (18.52, 73.86),
    "Jaipur": (26.91, 75.79),
    "Kochi": (9.93, 76.26),
    "Indore": (22.72, 75.86),
}
API = ("https://api.open-meteo.com/v1/forecast"
       "?latitude={lat}&longitude={lon}"
       "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
       "&timezone=Asia%2FKolkata&past_days=7&forecast_days=1")

DDL = """
CREATE TABLE IF NOT EXISTS staging_weather (
    city          TEXT,
    day           TEXT,
    temp_max_c    TEXT,
    temp_min_c    TEXT,
    precip_mm     TEXT
);
CREATE TABLE IF NOT EXISTS daily_weather (
    city          TEXT           NOT NULL,
    day           DATE           NOT NULL,
    temp_max_c    NUMERIC(4, 1)  NOT NULL,
    temp_min_c    NUMERIC(4, 1)  NOT NULL,
    temp_range_c  NUMERIC(4, 1)  NOT NULL,
    precip_mm     NUMERIC(6, 1)  NOT NULL,
    PRIMARY KEY (city, day)
);
"""

# The one transformation step, staging to target, entirely in SQL: cast the
# raw text to real types, derive the day's temperature range, and drop any
# row the API left incomplete.
TRANSFORM = """
INSERT INTO daily_weather (city, day, temp_max_c, temp_min_c, temp_range_c, precip_mm)
SELECT city,
       day::date,
       temp_max_c::numeric,
       temp_min_c::numeric,
       ROUND(temp_max_c::numeric - temp_min_c::numeric, 1),
       precip_mm::numeric
FROM staging_weather
WHERE temp_max_c IS NOT NULL
  AND temp_min_c IS NOT NULL
  AND precip_mm IS NOT NULL;
"""


def extract() -> list[tuple]:
    rows = []
    for city, (lat, lon) in CITIES.items():
        response = requests.get(API.format(lat=lat, lon=lon), timeout=15)
        response.raise_for_status()
        daily = response.json()["daily"]
        for i, day in enumerate(daily["time"]):
            rows.append((
                city,
                day,
                _text(daily["temperature_2m_max"][i]),
                _text(daily["temperature_2m_min"][i]),
                _text(daily["precipitation_sum"][i]),
            ))
    return rows


def _text(value):
    # Staging holds exactly what the API said - even a null - as raw text.
    # Typing and cleaning is the transformation step's job, in SQL.
    return None if value is None else str(value)


def main() -> int:
    try:
        rows = extract()
    except requests.RequestException as err:
        print(f"Could not reach the Open-Meteo API: {err}\n"
              "Check your internet connection and retry.", file=sys.stderr)
        return 1
    print(f"[1/3] extract   - {len(rows)} rows from the API "
          f"({len(CITIES)} cities, 8 days each)")

    try:
        conn = psycopg.connect(DB_URL, connect_timeout=5)
    except psycopg.Error:
        print("Could not reach PostgreSQL. Is it running, and does DB_URL "
              "point at it? See the README.", file=sys.stderr)
        return 1

    with conn:
        with conn.cursor() as cur:
            cur.execute(DDL)
            cur.execute("TRUNCATE staging_weather")
            cur.executemany(
                "INSERT INTO staging_weather VALUES (%s, %s, %s, %s, %s)",
                rows)
            print(f"[2/3] load      - {len(rows)} rows into 'staging_weather'")

            cur.execute("TRUNCATE daily_weather")
            cur.execute(TRANSFORM)
            cur.execute("SELECT COUNT(*) FROM daily_weather")
            target = cur.fetchone()[0]
            print(f"[3/3] transform - {target} clean rows in 'daily_weather'")
    conn.close()
    print("Pipeline finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
