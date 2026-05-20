
# Monthly Maintenance Tasks

1. Refresh metadata: `python manage.py refresh_metadata --limit 1000 --api-key 9c179ef2342597bccad54c238061343e`

2. Re-scrape movies: `python manage.py run_improved_scraper --spider tmdb_vidsrc_v2 --limit 50000 --max-pages 500`

3. Re-scrape series: `python manage.py run_improved_scraper --spider tmdb_vidsrc --limit 50000 --max-pages 500`

---

## One-Time Cleanup (January 2026)

**Delete upcoming unreleased content (2026+):**
```bash
python manage.py shell -c "from streaming.models import Movie; Movie.objects.filter(year__gte=2026).delete();"
```

**Then re-scrape with smart validation:**
- Movies: `python manage.py run_improved_scraper --spider tmdb_vidsrc_v2 --limit 50000 --max-pages 500`
- Series: `python manage.py run_improved_scraper --spider tmdb_vidsrc --limit 50000 --max-pages 500`
