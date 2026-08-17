# start-dataeng-python-pg

The starting point for the ingrid.fyi roadmap track that begins from a
running warehouse pipeline. This is the *before* state your track assumes:
one command that extracts from a public API, loads a staging table in
PostgreSQL, and runs one SQL step into a typed target table — and nothing
more. The track teaches everything else.

**Everything here runs locally. No accounts, no sign-ups, no cloud
warehouse.** The data comes from [Open-Meteo](https://open-meteo.com) — a
free, public weather API that needs no key and no account — because a
pipeline has to pull from somewhere real.

**What's inside:** `pipeline.py` — daily weather for four Indian cities
extracted from the API, loaded raw into `staging_weather` (everything as
text, exactly as the API said it), then one SQL transformation that casts,
cleans and derives into `daily_weather`, a target table with an explicit
schema and a real primary key. Every run truncates and reloads both tables.

## Run it

You need two things installed:

1. **Python 3.10 or newer** — check with `python --version`.
2. **A PostgreSQL to point at.** Pick whichever is easier:
   - **Docker (fastest):**
     `docker run -d --name start-pg -e POSTGRES_DB=start -e POSTGRES_USER=start -e POSTGRES_PASSWORD=change-me -p 5432:5432 postgres:16`
   - **PostgreSQL installed directly:** any version 14+. Create a database
     called `start` and a user that can use it.

Then, from the repository root:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python pipeline.py                     # Windows: .venv\Scripts\python
```

That's it — the pipeline's default connection matches the Docker command
above, so the local path needs no configuration. Using a different
PostgreSQL? Set `DB_URL` as shown in `.env.example` — it always overrides
the default.

## Schedule it

The pipeline is built to run unattended. This cron entry runs it every
morning at 06:00 — copy it into `crontab -e` when your track's checkpoint
asks for it (on Windows, Task Scheduler pointing at `python pipeline.py`
plays the same role):

```
0 6 * * * cd /path/to/start-dataeng-python-pg && .venv/bin/python pipeline.py
```

## You're ready when

- One command runs the whole pipeline and prints its three steps.
- `SELECT * FROM daily_weather ORDER BY city, day;` shows four cities with
  typed dates and temperatures — and `staging_weather` still holds the raw
  text the API answered.
- Running it **again** works and lands in the same state — every run
  truncates and reloads. That repeatability is what your track builds on.

That's the whole starting point. Open your track and take the first
checkpoint.

## Deliberately not included

So that your checkpoints have their work to do, this starter ships **no
orchestrator UI or dependency graph, no incremental loads (every run
truncates and reloads), no data-quality tests, and no warehouse modeling
beyond the two tables**. One extract, one load, one transformation. Your
first checkpoint changes that.

---

Built for [ingrid.fyi](https://ingrid.fyi). MIT licensed — fork it, break
it, rebuild it; that is what it is for.
