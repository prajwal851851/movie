import scrapy
import re
from streaming.models import Movie
import logging

class NepaliMovieSpider(scrapy.Spider):
    name = 'nepali'
    allowed_domains = ['nepmovies.com', 'youtube.com', 'youtu.be']
    
    custom_settings = {
        'ROBOTSTXT_OBEY': False,
        'DOWNLOAD_DELAY': 2.0,
        'CONCURRENT_REQUESTS': 2,
        'DEFAULT_REQUEST_HEADERS': {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'en-US,en;q=0.9',
            'Cache-Control': 'max-age=0',
            'Sec-Ch-Ua': '"Not/A)Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'Upgrade-Insecure-Requests': '1',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
        }
    }
    
    def __init__(self, limit=100, max_pages=10, *args, **kwargs):
        super(NepaliMovieSpider, self).__init__(*args, **kwargs)
        self.limit = int(limit)
        self.max_pages = int(max_pages)
        self.count = 0
        self.existing_slugs = set()
        self.stats = {
            'attempted': 0,
            'successful': 0,
            'skipped_existing': 0,
            'errors': 0
        }
        self._load_existing_movies()

    def spider_closed(self, spider):
        self.logger.info('\n' + '='*70)
        self.logger.info('NEPALI MOVIE SPIDER SUMMARY')
        self.logger.info('='*70)
        self.logger.info(f'Movies Attempted:     {self.stats["attempted"]}')
        self.logger.info(f'Successful:           {self.stats["successful"]}')
        self.logger.info(f'Already Exists:       {self.stats["skipped_existing"]}')
        self.logger.info('='*70 + '\n')

    def _load_existing_movies(self):
        """Avoid duplicate scraping by checking source URLs."""
        try:
            urls = Movie.objects.filter(source_site='nepmovies.com').values_list('source_url', flat=True)
            self.existing_slugs = {url.rstrip('/').split('/')[-1] for url in urls if '/' in url}
            self.logger.info(f'[INFO] Loaded {len(self.existing_slugs)} existing Nepali movies')
        except Exception as e:
            self.logger.warning(f'[WARNING] Could not load existing movies: {e}')

    def start_requests(self):
        url = 'https://nepmovies.com/movies'
        yield scrapy.Request(url, callback=self.parse, meta={'page': 1})

    def parse(self, response):
        page_num = response.meta.get('page', 1)
        
        # Select all movie links - using broader XPath to be sure
        movie_links = response.xpath('//a[contains(@href, "/movies/")]/@href').getall()
        # Remove duplicates while preserving order
        seen = set()
        unique_links = []
        for link in movie_links:
            full_url = response.urljoin(link)
            # Only include actual movie detail pages, not the 'movies' index itself
            if '/movies/' in full_url and full_url.rstrip('/') != 'https://nepmovies.com/movies':
                if full_url not in seen:
                    unique_links.append(full_url)
                    seen.add(full_url)
        
        self.logger.info(f"Page {page_num}: Found {len(unique_links)} unique movie links")
        if not unique_links:
            # Debug: Log the first 500 chars of response to see what we got
            self.logger.debug(f"Response snippet: {response.text[:500]}")

        for link in unique_links:
            if self.count >= self.limit:
                break
                
            slug = link.rstrip('/').split('/')[-1]
            if slug in self.existing_slugs:
                self.stats['skipped_existing'] += 1
                continue

            self.stats['attempted'] += 1
            yield scrapy.Request(
                link, 
                callback=self.parse_detail,
                headers=self.custom_settings['DEFAULT_REQUEST_HEADERS'],
                meta={'page': page_num}
            )

        # Pagination
        if page_num < self.max_pages and self.count < self.limit:
            # Try multiple pagination selectors
            next_page = (
                response.css("a[aria-label*='Next']::attr(href)").get() or 
                response.xpath('//a[contains(@aria-label, "Next")]/@href').get() or
                response.xpath('//a[contains(text(), "Next")]/@href').get()
            )
            
            if next_page:
                next_url = response.urljoin(next_page)
                self.logger.info(f"Navigating to page {page_num + 1}: {next_url}")
                yield scrapy.Request(
                    next_url, 
                    callback=self.parse,
                    headers=self.custom_settings['DEFAULT_REQUEST_HEADERS'],
                    meta={'page': page_num + 1}
                )

    def parse_detail(self, response):
        try:
            # Ensure slug is correctly extracted even with trailing slashes
            slug = response.url.rstrip('/').split('/')[-1]
            self.logger.info(f"Scraping detail for: {slug}")

            # Basic info
            title = response.xpath('//h1/text()').get()
            if not title:
                title = response.css('h1::text').get()
            
            if title:
                title = title.strip()
            
            if not title:
                self.logger.warning(f"Could not find title for {response.url}")
                return

            year_match = re.search(r'\((\d{4})\)', title)
            year = int(year_match.group(1)) if year_match else None
            # Clean title of year
            title = re.sub(r'\s*\(\d{4}\)', '', title).strip()

            synopsis = response.css('div.mb-8.tracking-wider p::text').get() or \
                       response.xpath('//p[contains(text(), "driver")]/text()').get() or \
                       response.xpath('//div[contains(@class, "tracking-wider")]//p/text()').get()
            
            if synopsis:
                synopsis = synopsis.strip()

            # Poster
            poster = response.css('img[alt*="Movie Cover"]::attr(src)').get() or \
                     response.css('img[alt*="Movie Cover"]::attr(data-src)').get()
            if not poster:
                poster = response.xpath('//img[contains(@alt, "Movie Cover")]/@src').get()

            # Video Link
            # Primary: Watch on YouTube button link
            video_link = response.xpath('//a[contains(text(), "Watch on YouTube")]/@href').get()
            
            # Secondary: Embedded Iframe
            if not video_link:
                iframe_src = response.css('iframe::attr(src)').get()
                if iframe_src:
                    video_link = response.urljoin(iframe_src)

            if not video_link:
                self.logger.warning(f"[ERROR] No video link found for: {title}")
                return

            # Construct Movie Item
            item = {}
            item['imdb_id'] = f'nep-{slug}'
            item['title'] = title
            item['year'] = year
            item['synopsis'] = synopsis or 'No synopsis available.'
            item['poster_url'] = poster or ''
            item['source_url'] = response.url
            item['source_site'] = 'nepmovies.com'
            item['content_type'] = 'movie'
            
            # Genres
            genres = response.xpath('//a[contains(@href, "/genre/")]/text()').getall()
            if not genres:
                genres = ['Nepali']
            else:
                genres = [g.strip() for g in genres if g.strip()]
                if 'Nepali' not in genres:
                    genres.append('Nepali')
            
            item['metadata'] = {
                'original_language': 'ne',
                'genres': genres
            }
            
            # Streaming link data
            item['stream_url'] = video_link
            item['server_name'] = 'YouTube' if 'youtube' in video_link.lower() else 'NepMovies'
            item['quality'] = 'HD'

            self.count += 1
            self.stats['successful'] += 1
            self.logger.info(f'[SUCCESS] [NEPALI] {title} ({year}) Scraped')
            
            yield item

        except Exception as e:
            self.logger.error(f'[ERROR] Error parsing movie detail {response.url}: {e}')
            import traceback
            self.logger.error(traceback.format_exc())
            self.stats['errors'] += 1
