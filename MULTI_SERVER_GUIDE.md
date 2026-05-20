# Multi-Server Scraping Guide

## Overview
The enhanced Goojara spider now supports **multiple streaming servers** per movie and implements **smart scraping** to avoid re-scraping already processed movies.

## Key Features

### 1. **Multiple Server Support**
The spider now extracts streaming links from multiple servers:
- **Dood** (Primary - most reliable)
- **Luluvdo** (New)
- **Vidsrc** (New - supports vidsrc-embed.ru)
- **Wootly**
- **Other servers**

### 2. **Smart Scraping**
- **Skips already scraped movies** - Won't re-process movies already in the database
- **Re-scrapes broken links** - Automatically identifies and re-scrapes movies with broken/inactive links
- **Error detection** - Identifies specific error patterns:
  - "Not Found"
  - "video you are looking for is not found"
  - "The media could not be loaded"
  - "server or network failed"
  - "format is not supported"

### 3. **Enhanced Database Model**
Each streaming link now tracks:
- `server_name` - Which server hosts the link (Dood, Luluvdo, Vidsrc, etc.)
- `error_message` - Error details if the link is broken
- `check_count` - Number of times the link has been checked
- `is_active` - Whether the link is currently working

## Usage

### Running the Enhanced Spider

**Basic usage (scrapes new movies only):**
```bash
cd d:\movie_scrape\movie_scrape\movie_scraper
scrapy crawl goojara_v2 -a limit=100
```

**With broken link re-scraping (default):**
```bash
scrapy crawl goojara_v2 -a limit=100 -a rescrape_broken=True
```

**Skip broken link re-scraping:**
```bash
scrapy crawl goojara_v2 -a limit=100 -a rescrape_broken=False
```

**Custom pagination:**
```bash
scrapy crawl goojara_v2 -a limit=200 -a max_pages=10
```

### How Smart Scraping Works

1. **On startup**, the spider loads:
   - All existing movie URLs from the database
   - All movies with broken/inactive streaming links

2. **During scraping**:
   - If a movie URL is already in the database AND has working links → **SKIP**
   - If a movie URL has broken links → **RE-SCRAPE** to find new working links
   - If a movie URL is new → **SCRAPE**

3. **For each movie**, the spider:
   - Extracts ALL available streaming servers
   - Prioritizes servers: Dood > Luluvdo > Vidsrc > Wootly > Others
   - Creates separate database entries for each server
   - Validates each link before saving

### Frontend Features

**Available Servers Display:**
When you click on a movie, you'll see:
```
Available Servers:
- Dood - HD (EN)
- Luluvdo - HD (EN)
- Vidsrc - 720p (EN)
```

**Server Switching:**
- Click any server to switch instantly
- If one server fails, try another
- All servers are embedded and playable in the browser

**Supported Formats:**
- Dood embeds (iframe)
- Luluvdo embeds (iframe)
- Vidsrc embeds (iframe)
- Direct video files (video.js player)
- M3U8 streams (HLS)

## Server Priority

The spider tries servers in this order:
1. **Dood** - Most reliable, works perfectly with frontend
2. **Luluvdo** - Good alternative, supports most formats
3. **Vidsrc** - Includes vidsrc-embed.ru support
4. **Wootly** - Additional backup
5. **Others** - Any other available servers

## Database Schema

### StreamingLink Model
```python
class StreamingLink(models.Model):
    movie = ForeignKey(Movie)
    stream_url = URLField()
    server_name = CharField()      # NEW: Server identifier
    quality = CharField()
    language = CharField()
    is_active = BooleanField()
    last_checked = DateTimeField()
    error_message = TextField()    # NEW: Error tracking
    check_count = IntegerField()   # NEW: Check counter
```

## Troubleshooting

### If a server doesn't work:
1. Check the browser console for CSP errors
2. Verify the domain is in the CSP policy (index.html line 7)
3. Try another available server from the list

### If scraping is slow:
- The spider processes each server sequentially to avoid detection
- Reduce `limit` parameter for faster testing
- Use `rescrape_broken=False` to skip re-scraping

### If movies are being re-scraped unnecessarily:
- Check that the database migrations ran successfully
- Verify `is_active=True` for working links in the database
- Check the spider logs for "Skipping already scraped movie" messages

## Performance Optimization

**Smart scraping saves time by:**
- Not re-processing 1000s of already-scraped movies
- Only re-checking movies with known broken links
- Extracting multiple servers in one pass

**Example:**
- Old behavior: Scrapes 1000 movies, re-processes all 1000 every time
- New behavior: Scrapes 1000 movies once, then only processes NEW movies + broken links

## API Response Format

The API now returns server information:
```json
{
  "imdb_id": "goojara_m12345",
  "title": "Movie Title",
  "links": [
    {
      "stream_url": "https://dood.to/...",
      "server_name": "Dood",
      "quality": "HD",
      "language": "EN",
      "is_active": true
    },
    {
      "stream_url": "https://luluvdo.com/...",
      "server_name": "Luluvdo",
      "quality": "HD",
      "language": "EN",
      "is_active": true
    }
  ]
}
```

## Migration Notes

**Database changes applied:**
- Added `server_name` field to StreamingLink
- Added `error_message` field for error tracking
- Added `check_count` field for monitoring

**Migration files created:**
- `streaming/migrations/0003_streaminglink_check_count_and_more.py`

**Already applied:** ✓ Migrations have been run successfully

## Best Practices

1. **Start with small limits** for testing: `limit=10`
2. **Enable broken link re-scraping** to maintain link quality
3. **Monitor the logs** to see which servers are being extracted
4. **Use the frontend** to verify all servers work correctly
5. **Keep Dood as primary** - it's the most reliable

## Future Enhancements

Potential improvements:
- Automatic link validation on a schedule
- Server health monitoring
- Automatic server preference based on success rate
- Parallel server extraction for faster scraping
