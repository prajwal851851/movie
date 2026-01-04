import scrapy

class TestSpider(scrapy.Spider):
    name = 'test_spider'
    
    def start_requests(self):
        self.logger.info("TEST SPIDER STARTING")
        yield scrapy.Request('https://api.themoviedb.org/3/discover/movie?api_key=9c179ef2342597bccad54c238061343e', callback=self.parse)
        
    def parse(self, response):
        self.logger.info("TEST SPIDER RECEIVED RESPONSE")
        yield {'status': 'success'}
