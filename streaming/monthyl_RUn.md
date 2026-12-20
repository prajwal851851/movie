
# Monthly Maintenance Tasks

## 0. One-time setup (only if `.venv` is missing)

The system `python` on PATH is broken (it points at a removed Python 3.13 install), so use the
project virtual environment. Recreate it with:

```bat
cd /d D:\movie\movie
uv venv .venv --python 3.12
uv pip install -p .venv\Scripts\python.exe -r requirements.txt
```

Every session, activate it first:

```bat
cd /d D:\movie\movie
.venv\Scripts\activate
```

`.env` in this folder must contain `DATABASE_URL` (the Supabase connection string) — without it
Django silently falls back to an empty local `db.sqlite3` and the scrape writes nowhere useful.

## 1. Refresh metadata

```bat
python manage.py refresh_metadata --limit 1000 --api-key 9c179ef2342597bccad54c238061343e
```

## 2. Re-scrape movies

```bat
python manage.py run_improved_scraper --spider tmdb_vidsrc_v2 --limit 50000 --max-pages 500
```

## 3. Re-scrape series

```bat
python manage.py run_improved_scraper --spider tmdb_vidsrc --limit 50000 --max-pages 500
```

---

## One-Time Cleanup (January 2026)

**Delete upcoming unreleased content (2026+):**
```bat
python manage.py shell -c "from streaming.models import Movie; Movie.objects.filter(year__gte=2026).delete();"
```

**Then re-scrape with smart validation:**
- Movies: `python manage.py run_improved_scraper --spider tmdb_vidsrc_v2 --limit 50000 --max-pages 500`
- Series: `python manage.py run_improved_scraper --spider tmdb_vidsrc --limit 50000 --max-pages 500`
