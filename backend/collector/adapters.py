"""Public JobPosting structured data adapters. No private APIs or authentication."""

import json
import re
from urllib.parse import urlsplit

from parsel import Selector


class JobBoardAdapter:
    def __init__(self, name, domain, start_urls, detail_pattern, sitemap_pattern=None):
        self.name = name
        self.domain = domain
        self.start_urls = tuple(start_urls)
        self.detail_pattern = re.compile(detail_pattern)
        self.sitemap_pattern = re.compile(sitemap_pattern) if sitemap_pattern else None

    def allowed(self, url):
        parts = urlsplit(url)
        return parts.scheme == "https" and parts.netloc.lower() in {
            self.domain,
            f"www.{self.domain}",
        }

    def is_detail(self, url):
        return self.allowed(url) and bool(self.detail_pattern.match(urlsplit(url).path))

    def discover(self, response):
        # Sitemap XML (including gzip, handled by Scrapy) or public HTML links.
        if response.url.endswith((".xml", ".xml.gz")):
            selector = Selector(text=response.text, type="xml")
            entries = selector.xpath("//*[local-name()='url' or local-name()='sitemap']")
            # Start with recently modified postings, then discover older entries.
            entries = sorted(
                entries,
                key=lambda entry: (
                    entry.xpath("./*[local-name()='lastmod']/text()").get() or "",
                    entry.xpath("./*[local-name()='loc']/text()").get() or "",
                ),
                reverse=True,
            )
            urls = [entry.xpath("./*[local-name()='loc']/text()").get() for entry in entries]
        else:
            urls = response.css("a::attr(href)").getall()
        for value in urls:
            if not value:
                continue
            url = response.urljoin(value.strip())
            if self.allowed(url) and (
                self.is_detail(url)
                or self.sitemap_pattern
                and self.sitemap_pattern.fullmatch(urlsplit(url).path)
            ):
                yield url

    def postings(self, response):
        for value in response.css('script[type="application/ld+json"]::text').getall():
            try:
                document = json.loads(value)
            except (ValueError, TypeError):
                continue
            yield from find_postings(document)


def find_postings(value):
    if isinstance(value, list):
        for item in value:
            yield from find_postings(item)
    elif isinstance(value, dict):
        types = value.get("@type", [])
        types = [types] if isinstance(types, str) else types
        if isinstance(types, list) and "JobPosting" in types:
            yield value
        else:
            for item in value.values():
                if isinstance(item, (dict, list)):
                    yield from find_postings(item)


ADAPTERS = {
    "jobvision": JobBoardAdapter(
        "JobVision",
        "jobvision.ir",
        ["https://jobvision.ir/sitemap.xml"],
        r"^/jobs/\d+(?:/|$)",
        r"/sitemap/jobposts-\d+\.xml(?:\.gz)?",
    ),
    "jobinja": JobBoardAdapter(
        "Jobinja",
        "jobinja.ir",
        ["https://jobinja.ir/jobs"],
        r"^/(?:companies/[^/]+/jobs/[^/]+|jobs/[^/]+)(?:/|$)",
        r"/.*jobpost.*\.xml(?:\.gz)?",
    ),
    "karboom": JobBoardAdapter(
        "Karboom",
        "karboom.io",
        [
            "https://karboom.io/jobs",
            "https://karboom.io/jobs/programming-and-software",
            "https://karboom.io/jobs/it-network-hardware",
            "https://karboom.io/jobs/product-manager",
        ],
        r"^/jobs/[a-z0-9]{6}/[^/]+/?$",
        r"/sitemap/sitemap-jobs-\d+\.xml",
    ),
    "quera": JobBoardAdapter(
        "Quera",
        "quera.org",
        ["https://quera.org/sitemap_careers.xml"],
        r"^/magnet/jobs/[a-z0-9]{5}/?$",
        r"/sitemap_careers\.xml",
    ),
}
