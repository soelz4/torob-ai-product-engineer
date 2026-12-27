"""Isolate Scrapy's reactor in a subprocess so scheduled runs can be repeated."""

import gzip
import io
import json
import sys
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.http import XmlResponse
from w3lib.url import safe_url_string

from .adapters import ADAPTERS


class BoardSpider(scrapy.Spider):
    name = "torobjob"
    handle_httpstatus_list = [403, 404, 410, 429, 500, 502, 503, 504]

    def __init__(self, adapter, urls, robots, limit, result, known_urls, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.adapter = adapter
        self.start_urls = urls
        self.robots = robots
        self.limit = limit
        self.result = result
        self.known_urls = {safe_url_string(url) for url in known_urls}
        self.host = urlsplit(urls[0]).netloc
        self.scheduled = set()
        self.blocked = False

    def request_url(self, url):
        url = safe_url_string(url)
        if self.blocked or len(self.scheduled) >= self.limit or url in self.scheduled:
            return
        if (
            urlsplit(url).netloc != self.host
            or not self.adapter.allowed(url)
            or not self.robots.can_fetch(self.settings["USER_AGENT"], url)
        ):
            return
        self.scheduled.add(url)
        return scrapy.Request(url, callback=self.parse, errback=self.failed)

    async def start(self):
        for url in self.start_urls:
            request = self.request_url(url)
            if request:
                yield request

    def failed(self, failure):
        self.result["errors"].append(str(failure.value)[:300])

    def parse(self, response):
        if response.status in (403, 429):
            self.blocked = True
            self.result["errors"].append(f"HTTP {response.status}: {response.url}")
            self.crawler.engine.close_spider(self, "source_blocked")
            return
        if response.status in (404, 410) and self.adapter.is_detail(response.url):
            self.result["expired"].append(response.url)
            return
        if response.status != 200:
            self.result["errors"].append(f"HTTP {response.status}: {response.url}")
            return
        if response.body.startswith(b"\x1f\x8b"):
            with gzip.GzipFile(fileobj=io.BytesIO(response.body)) as archive:
                body = archive.read(20_000_001)
            if len(body) > 20_000_000:
                self.result["errors"].append(f"Sitemap exceeds size limit: {response.url}")
                return
            response = XmlResponse(response.url, body=body, encoding="utf-8")
        if self.adapter.is_detail(response.url):
            postings = list(self.adapter.postings(response))
            if not postings:
                self.result["errors"].append(f"No JobPosting structured data: {response.url}")
            for posting in postings:
                self.result["postings"].append({"url": response.url, "data": posting})
            return
        for url in self.adapter.discover(response):
            if safe_url_string(url) in self.known_urls:
                continue
            request = self.request_url(url)
            if request:
                yield request


def run(config):
    adapter = ADAPTERS[config["adapter"]]
    urls = config["urls"]
    user_agent = config["user_agent"]
    if not urls or any(not adapter.allowed(url) for url in urls):
        raise ValueError("Configure HTTPS start URLs on the source's public domain")
    if len({urlsplit(url).netloc for url in urls}) != 1:
        raise ValueError("Use one public hostname per source configuration")
    # Fail closed if robots.txt cannot be retrieved. No redirects, retries or bypasses.
    robots_url = f"https://{urlsplit(urls[0]).netloc}/robots.txt"
    response = requests.get(
        robots_url, headers={"User-Agent": user_agent}, timeout=15, allow_redirects=False
    )
    if response.status_code != 200 or "<html" in response.text[:300].lower():
        raise ValueError(f"Robots rules unavailable (HTTP {response.status_code})")
    robots = RobotFileParser(robots_url)
    robots.parse(response.text.splitlines())
    if not any(robots.can_fetch(user_agent, url) for url in urls):
        raise ValueError("Configured URLs are disallowed by robots.txt")
    rate = robots.request_rate(user_agent)
    rate_delay = rate.seconds / rate.requests if rate and rate.requests else 0
    delay = max(config["delay"], robots.crawl_delay(user_agent) or 0, rate_delay, 2)
    result = {"postings": [], "expired": [], "errors": []}
    process = CrawlerProcess(
        settings={
            "USER_AGENT": user_agent,
            "ROBOTSTXT_OBEY": True,
            "CONCURRENT_REQUESTS": 1,
            "CONCURRENT_REQUESTS_PER_DOMAIN": 1,
            "DOWNLOAD_DELAY": delay,
            "RANDOMIZE_DOWNLOAD_DELAY": False,
            "DOWNLOAD_TIMEOUT": 20,
            "DOWNLOAD_MAXSIZE": 20_000_000,
            "RETRY_ENABLED": False,
            "REDIRECT_ENABLED": False,
            "COOKIES_ENABLED": False,
            "TELNETCONSOLE_ENABLED": False,
            "LOG_LEVEL": "WARNING",
            "CLOSESPIDER_TIMEOUT": 800,
            "SCHEDULER_MEMORY_QUEUE": "scrapy.squeues.FifoMemoryQueue",
        }
    )
    crawler = process.create_crawler(BoardSpider)
    process.crawl(
        crawler,
        adapter=adapter,
        urls=urls,
        robots=robots,
        limit=config["limit"],
        result=result,
        known_urls=config.get("known_urls", []),
    )
    process.start()
    stats = crawler.stats.get_stats()
    if stats.get("spider_exceptions/count") or stats.get("finish_reason") not in ("finished",):
        result["errors"].append(f"Crawler finish status: {stats.get('finish_reason', 'unknown')}")
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.load(sys.stdin)), ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"postings": [], "expired": [], "errors": [str(exc)]}, ensure_ascii=False))
        sys.exit(1)
