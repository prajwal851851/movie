import scrapy
from scrapy import signals
import json
import os
import datetime
from scraper.items import MovieItem
from streaming.models import Movie


class TmdbVidsrcSpider(scrapy.Spider):
    name = 'tmdb_vidsrc'
    
    custom_settings = {
        'ROBOTSTXT_OBEY': False,
        'DOWNLOAD_DELAY': 0.9,  # Increased to avoid 429 errors
        'CONCURRENT_REQUESTS': 6,  # Reduced to be more respectful
        'AUTOTHROTTLE_ENABLED': True,
        'AUTOTHROTTLE_START_DELAY': 1.0,
        'AUTOTHROTTLE_MAX_DELAY': 5.0,
        'AUTOTHROTTLE_TARGET_CONCURRENCY': 2.0,  # Very conservative
        'RETRY_TIMES': 5,  # Retry failed requests more times
        'RETRY_HTTP_CODES': [429, 500, 502, 503, 504],  # Retry on rate limit
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    def __init__(self, api_key=None, limit=100, max_pages=5, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        if not api_key:
            raise ValueError('TMDB API key is required. Use --api-key parameter')
        
        self.api_key = api_key
        self.limit = int(limit)
        self.max_pages = int(max_pages)
        self.movie_id = kwargs.get('movie_id')
        self.sync_trending = kwargs.get('sync_trending', 'false').lower() == 'true'
        self.count = 0
        self.existing_imdb_ids = set()
        
        # Statistics
        self.stats = {
            'attempted': 0,
            'successful': 0,
            'skipped_no_imdb': 0,
            'skipped_existing': 0,
            'errors': 0
        }
        
        self._load_existing_movies()
    
    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        crawler.signals.connect(spider.spider_closed, signal=signals.spider_closed)
        return spider
    
    def spider_closed(self, spider):
        """Show final statistics"""
        self.logger.info('\n' + '='*70)
        self.logger.info('🎬 TMDB-VIDSRC SPIDER SUMMARY')
        self.logger.info('='*70)
        self.logger.info(f'Movies Attempted:     {self.stats["attempted"]}')
        self.logger.info(f'✓ Successful:         {self.stats["successful"]}')
        self.logger.info(f'⊘ No IMDb ID:         {self.stats["skipped_no_imdb"]}')
        self.logger.info(f'⊘ Already Exists:     {self.stats["skipped_existing"]}')
        if self.stats['errors'] > 0:
            self.logger.info(f'❌ Errors:            {self.stats["errors"]}')
        self.logger.info('='*70 + '\n')
    
    def _load_existing_movies(self):
        """Load existing IMDb IDs that have active links (to avoid duplicates)"""
        import re
        from streaming.models import StreamingLink
        from django.db.models import Exists, OuterRef
        
        try:
            # Only load IMDb IDs for series that have at least one active link
            # This allows re-processing of series where all links are broken
            movies_with_active_links = Movie.objects.filter(
                Exists(
                    StreamingLink.objects.filter(
                        movie=OuterRef('pk'),
                        is_active=True
                    )
                )
            ).values_list('imdb_id', flat=True)
            
            self.existing_imdb_ids = set(movies_with_active_links)
            
            # Load TMDB IDs from source_url (only for series with active links)
            self.existing_tmdb_ids = set()
            urls = Movie.objects.filter(
                source_url__contains='themoviedb.org/tv/',
                pk__in=Movie.objects.filter(
                    Exists(
                        StreamingLink.objects.filter(
                            movie=OuterRef('pk'),
                            is_active=True
                        )
                    )
                )
            ).values_list('source_url', flat=True)
            
            for url in urls:
                match = re.search(r'/tv/(\d+)', url)
                if match:
                    self.existing_tmdb_ids.add(int(match.group(1)))
            
            self.logger.info(f'📚 Loaded {len(self.existing_imdb_ids)} series WITH active links to skip')
            self.logger.info(f'💡 Series with NO active links will be re-processed for new links')
        except Exception as e:
            self.logger.warning(f'⚠️  Could not load existing series: {e}')
    
    async def start(self):
        """Scrapy 2.13+ uses start() instead of start_requests()."""
        for request in self.start_requests():
            yield request

    def start_requests(self):
        """Lean Start: Yield only page 1 for each period/sort, subsequent pages handled by callback"""
        if self.movie_id:
            self.logger.info(f'🎯 SINGLE SERIES MODE: Fetching TMDB ID {self.movie_id}...')
            detail_url = f'https://api.themoviedb.org/3/tv/{self.movie_id}?api_key={self.api_key}&append_to_response=external_ids,credits,keywords'
            yield scrapy.Request(
                detail_url,
                callback=self.parse_tv_detail,
                meta={'tmdb_id': self.movie_id},
                priority=10
            )
            return

        if self.sync_trending:
            self.logger.info('🚀 SYNC MODE (TV): Fetching trending shows and new releases...')
            # 1. Trending TV
            yield scrapy.Request(
                f'https://api.themoviedb.org/3/trending/tv/day?api_key={self.api_key}',
                callback=self.parse_popular_tv,
                meta={'page': 1, 'period': 'Trending Today', 'sort': 'trending', 'priority': 20}
            )
            # 2. TV Airing Today
            yield scrapy.Request(
                f'https://api.themoviedb.org/3/tv/airing_today?api_key={self.api_key}&region=US',
                callback=self.parse_popular_tv,
                meta={'page': 1, 'period': 'Airing Today', 'sort': 'today', 'priority': 15}
            )
            return

        self.logger.info('--- SPIDER STARTING: SERIES DEEP CRAWL MODE (1990-2026) ---')
        
        import datetime
        now = datetime.datetime.now()
        current_year = now.year
        
        sort_options = [
            'popularity.desc',
            'vote_average.desc',
            'first_air_date.desc',
            'vote_count.desc',
            'popularity.asc',
        ]
        
        # 1. High-Volume: Monthly (2000-2026 - All Series)
        for year in range(2026, 1999, -1):
            for month in range(12, 0, -1):
                startDate = f"{year}-{month:02d}-01"
                import calendar
                try:
                    last_day = calendar.monthrange(year, month)[1]
                except:
                    last_day = 30
                endDate = f"{year}-{month:02d}-{last_day}"
                
                for sort_method in sort_options:
                    # ONLY yield page 1
                    url = (
                        f'https://api.themoviedb.org/3/discover/tv?'
                        f'api_key={self.api_key}&'
                        f'first_air_date.gte={startDate}&'
                        f'first_air_date.lte={endDate}&'
                        f'include_adult=true&'
                        f'page=1&'
                        f'sort_by={sort_method}'
                    )
                    yield scrapy.Request(
                        url, 
                        callback=self.parse_popular_tv, 
                        meta={
                            'page': 1, 
                            'period': f'{year}-{month:02d}', 
                            'sort': sort_method,
                            'is_monthly': True,
                            'year': year,
                            'month': month
                        },
                        priority=1 # Discovery priority
                    )

        # 2. Deep Crawl: Historical (Temporarily Disabled to target 2026 Q1)
        """
        for year in range(2025, 1949, -1):
            for sort_method in sort_options:
                url = (
                    f'https://api.themoviedb.org/3/discover/tv?'
                    f'api_key={self.api_key}&'
                    f'first_air_date_year={year}&'
                    f'include_adult=true&'
                    f'page=1&'
                    f'sort_by={sort_method}'
                )
                yield scrapy.Request(
                    url, 
                    callback=self.parse_popular_tv, 
                    meta={
                        'page': 1, 
                        'period': str(year), 
                        'sort': sort_method,
                        'is_monthly': False,
                        'year': year
                    },
                    priority=1
                )
        """
    
    def parse_popular_tv(self, response):
        """Parse discovered TV shows list with incremental paging"""
        page = response.meta.get('page', 1)
        period = response.meta.get('period')
        sort = response.meta.get('sort', 'unknown')
        
        try:
            data = json.loads(response.text)
            shows = data.get('results', [])
            total_pages = data.get('total_pages', 1)
            
            if not shows: 
                return

            self.logger.info(f'📅 TV {period} | Page {page}/{min(self.max_pages, 500, total_pages)} ({sort}): Found {len(shows)} items')
            
            for show in shows:
                if self.count >= self.limit * 2: return
                
                show_id = show.get('id')
                if not show_id: continue
                
                # EARLY SKIP
                if show_id in getattr(self, 'existing_tmdb_ids', set()):
                    self.stats['skipped_existing'] += 1
                    continue
                
                detail_url = f'https://api.themoviedb.org/3/tv/{show_id}?api_key={self.api_key}&append_to_response=external_ids,credits,keywords'
                yield scrapy.Request(
                    detail_url, 
                    callback=self.parse_tv_detail, 
                    meta={'tmdb_id': show_id},
                    priority=5 # Detail priority
                )

            # INCREMENTAL PAGING: If there are more results, yield next page
            max_p = min(self.max_pages, 500) # TMDB API hard cap is 500
            if page < total_pages and page < max_p:
                next_page = page + 1
                
                # Reconstruct URL
                if response.meta.get('is_monthly'):
                    year = response.meta['year']
                    month = response.meta['month']
                    import calendar
                    last_day = calendar.monthrange(year, month)[1]
                    url = (
                        f'https://api.themoviedb.org/3/discover/tv?'
                        f'api_key={self.api_key}&'
                        f'first_air_date.gte={year}-{month:02d}-01&'
                        f'first_air_date.lte={year}-{month:02d}-{last_day}&'
                        f'include_adult=true&'
                        f'page={next_page}&'
                        f'sort_by={sort}'
                    )
                else:
                    import datetime
                    year = response.meta.get('year', datetime.datetime.now().year)
                    url = (
                        f'https://api.themoviedb.org/3/discover/tv?'
                        f'api_key={self.api_key}&'
                        f'first_air_date_year={year}&'
                        f'include_adult=true&'
                        f'page={next_page}&'
                        f'sort_by={sort}'
                    )
                
                yield scrapy.Request(
                    url, 
                    callback=self.parse_popular_tv, 
                    meta=response.meta | {'page': next_page},
                    priority=1 # Keep discovery priority low
                )
        except Exception as e:
            self.logger.error(f'❌ Error parsing popular TV: {e}')

    def validate_series_link(self, response):
        """Check if the provider actually has the series content"""
        item = response.meta['item']
        vidsrc_to_url = response.meta['vidsrc_to_url']
        vidsrc_me_url = response.meta['vidsrc_me_url']
        year = response.meta['year']
        status = response.meta['status']
        
        html_content = response.text.lower()
        content_len = len(response.text)
        
        # Markers that indicate the media is unavailable
        unavailable_markers = [
            "media is unavailable",
            "this video is not available",
            "video not found",
            "no link found",
            "at the moment",
            "unavailable",
            "404 not found",
            "could not find",
            "content not available",
            "please try again later"
        ]
        
        # STRICT VALIDATION:
        # 1. Status must be 200 (vidsrc.me returns 404 for missing)
        # 2. Content must be reasonably large (success is ~13kb, error is ~1kb)
        # 3. No "unavailable" markers in HTML
        is_unavailable = any(marker in html_content for marker in unavailable_markers)
        
        if response.status != 200 or content_len < 6000 or is_unavailable:
            self.logger.warning(f'⏭️ Skipping [SERIES] {item["title"]} ({year}) - Media unavailable (Status: {response.status}, Len: {content_len})')
            return

        # If we reached here, the link is likely valid
        self.count += 1
        self.stats['successful'] += 1
        log_icon = '📅' if status == 'Upcoming' else '✓'
        self.logger.info(f'{log_icon} [SERIES] {item["title"]} ({year}) - Link Validated!')

        # Yield link 1: VidSrc To
        item_to = item.copy()
        item_to['stream_url'] = vidsrc_to_url
        item_to['server_name'] = 'VidSrc To'
        yield item_to

        # Yield link 2: VidSrc Me
        item_me = item.copy()
        item_me['stream_url'] = vidsrc_me_url
        item_me['server_name'] = 'VidSrc Me'
        yield item_me


    def parse_tv_detail(self, response):
        """Parse individual TV show details"""
        try:
            data = json.loads(response.text)
            imdb_id = data.get('external_ids', {}).get('imdb_id')
            
            if not imdb_id:
                self.stats['skipped_no_imdb'] += 1
                return

            # IMDB ID SKIP
            if imdb_id in self.existing_imdb_ids:
                self.stats['skipped_existing'] += 1
                return
            
            self.stats['attempted'] += 1

            # Determine Status for TV
            tmdb_status = data.get('status', 'Unknown')
            year_val = None
            if data.get('first_air_date'):
                try:
                    year_val = int(data['first_air_date'][:4])
                except:
                    pass
            
            import datetime
            current_year = datetime.datetime.now().year
            
            # TV Released statuses: "Released", "Returning Series", "Ended", "Canceled"
            released_statuses = ['Released', 'Returning Series', 'Ended', 'Canceled']
            if tmdb_status not in released_statuses or (year_val and year_val > current_year):
                status = 'Upcoming'
            else:
                status = 'Released'

            vidsrc_to_url = f'https://vidsrc.to/embed/tv/{imdb_id}'
            vidsrc_me_url = f'https://vidsrc.me/embed/tv?imdb={imdb_id}'
            
            year = None
            if data.get('first_air_date'):
                try: year = int(data['first_air_date'][:4])
                except: pass
            
            # Extract Crew for TV (Created By is more relevant for series)
            directors = [p['name'] for p in data.get('created_by', [])]
            # Use credits for writers/producers if available
            writers = [p['name'] for p in data.get('credits', {}).get('crew', []) if p.get('job') in ['Writer', 'Story Editor', 'Executive Producer']]
            
            # Extract Keywords (TV uses 'results' key)
            keywords = [k['name'] for k in data.get('keywords', {}).get('results', [])]
            
            # Extract Genres
            genres = [g['name'] for g in data.get('genres', [])]

            # Extract seasons data
            seasons = []
            for season in data.get('seasons', []):
                if season.get('season_number', 0) > 0: # Skip specials (season 0) usually
                    seasons.append({
                        'season_number': season.get('season_number'),
                        'episode_count': season.get('episode_count'),
                        'name': season.get('name'),
                        'air_date': season.get('air_date'),
                        'poster_path': season.get('poster_path')
                    })

            item = MovieItem()
            item['imdb_id'] = imdb_id
            item['title'] = data.get('name', 'Unknown') # TV uses 'name'
            item['year'] = year
            item['synopsis'] = data.get('overview', '')
            item['poster_url'] = f"https://image.tmdb.org/t/p/w500{data['poster_path']}" if data.get('poster_path') else ''
            item['source_site'] = 'tmdb_vidsrc'
            item['source_url'] = f"https://www.themoviedb.org/tv/{data['id']}"
            item['quality'] = 'HD'
            item['language'] = 'EN'
            item['content_type'] = 'series'
            
            # Extended Metadata
            item['metadata'] = {
                'seasons': seasons,
                'number_of_episodes': data.get('number_of_episodes'),
                'number_of_seasons': data.get('number_of_seasons'),
                'genres': genres,
                'user_score': data.get('vote_average'),
                'directors': directors, # Using created_by for TV
                'writers': writers[:5], # Credits can be long
                'original_title': data.get('original_name'),
                'status': status,
                'original_language': data.get('original_language'),
                'budget': None, # Usually 0 for TV
                'revenue': None,
                'keywords': keywords,
                'runtime': data.get('episode_run_time', [None])[0] if data.get('episode_run_time') else None,
                'avg_runtime': data.get('episode_run_time')
            }

            # Instead of yielding immediately, we validate the link first using vidsrc.me
            # (vidsrc.me correctly returns 404 for missing content, vidsrc.to does not)
            self.logger.info(f'🔍 Validating link for [SERIES] {item["title"]} ({year})...')
            
            yield scrapy.Request(
                vidsrc_me_url,
                callback=self.validate_series_link,
                meta={
                    'item': item,
                    'vidsrc_to_url': vidsrc_to_url,
                    'vidsrc_me_url': vidsrc_me_url,
                    'year': year,
                    'status': status,
                    'handle_httpstatus_list': [404] # We want to catch the 404
                },
                priority=10 # Higher priority for validation requests
            )

        except Exception as e:
            self.logger.error(f'❌ Error processing TV show: {e}')
