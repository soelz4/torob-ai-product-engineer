import json
from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from scrapy.http import HtmlResponse, XmlResponse

from collector.adapters import ADAPTERS
from collector.runner import run
from jobs.models import CrawlRun, Job, Listing, Source
from jobs.normalization import description_text, normalize, normalize_posting
from jobs.services import upsert_listing
from jobs.tasks import collect_source, expire_jobs


def posting(**overrides):
    values = {
        "external_id": "123",
        "url": "https://jobvision.ir/jobs/123/test",
        "title": "مهندس پایتون",
        "company": "تیم نمونه",
        "description": "Python Django PostgreSQL",
        "location": "تهران",
        "category": "مهندسی نرم‌افزار",
        "employment_type": "full_time",
        "workplace": "remote",
        "experience": "mid",
        "salary_min": 40_000_000,
        "salary_max": 65_000_000,
        "published_at": timezone.now(),
        "valid_through": timezone.now() + timedelta(days=7),
    }
    return {**values, **overrides}


class AggregationTests(TestCase):
    def setUp(self):
        self.vision = Source.objects.create(slug="jobvision", name="JobVision", adapter="jobvision")
        self.inja = Source.objects.create(slug="jobinja", name="Jobinja", adapter="jobinja")

    def test_escaped_description_markup_is_cleaned(self):
        value = description_text(
            "&lt;h2&gt;مهارت‌ها&lt;/h2&gt;&lt;p&gt;Python &amp;amp; Django&lt;/p&gt;"
        )
        self.assertEqual(value, "مهارت‌ها\nPython & Django")

    def test_ingestion_is_idempotent_and_deduplicates_between_sources(self):
        first = upsert_listing(self.vision, posting())
        upsert_listing(self.vision, posting(description="Updated Python Django description"))
        second = upsert_listing(
            self.inja,
            posting(external_id="ABC", url="https://jobinja.ir/jobs/ABC", company="تيم نمونه"),
        )
        self.assertEqual(first.job_id, second.job_id)
        self.assertEqual(Job.objects.count(), 1)
        self.assertEqual(Listing.objects.count(), 2)
        response = self.client.get("/api/jobs/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"][0]["listings"]), 2)

    def test_filtered_search_and_company_profile(self):
        listing = upsert_listing(self.vision, posting())
        upsert_listing(
            self.inja,
            posting(
                external_id="2",
                title="Sales Manager",
                company="Sales Co",
                location="شیراز",
                employment_type="part_time",
                salary_min=20_000_000,
                salary_max=30_000_000,
            ),
        )
        response = self.client.get(
            "/api/jobs/",
            {
                "q": "پايتون",
                "location": "تهران",
                "salary_min": 50_000_000,
                "employment_type": "full_time",
                "experience": "mid",
                "workplace": "remote",
                "days": "7",
                "source": "jobvision",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["id"], listing.job_id)
        response = self.client.get("/api/jobs/", {"ids": str(listing.job_id)})
        self.assertEqual(response.json()["count"], 1)
        response = self.client.get(f"/api/companies/{listing.job.company_id}/")
        self.assertEqual(response.json()["active_jobs"], 1)
        facets = self.client.get("/api/jobs/facets/").json()
        self.assertEqual(facets["total"], 2)
        self.assertIn("تهران", facets["locations"])
        first_page = self.client.get("/api/jobs/", {"page_size": 1}).json()
        self.assertTrue(first_page["next"].startswith("/api/jobs/"))
        self.assertEqual(len(self.client.get(first_page["next"]).json()["results"]), 1)

    def test_expires_only_the_expired_source(self):
        first = upsert_listing(
            self.vision, posting(valid_through=timezone.now() - timedelta(days=1))
        )
        second = upsert_listing(self.inja, posting(external_id="ABC"))
        self.assertFalse(first.is_active)
        self.assertEqual(self.client.get("/api/jobs/").json()["count"], 1)
        Listing.objects.filter(pk=second.pk).update(
            valid_through=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(expire_jobs(), 1)
        self.assertEqual(self.client.get("/api/jobs/").json()["count"], 0)

    @patch("jobs.tasks.subprocess.run")
    def test_failed_collection_preserves_existing_listings(self, process):
        self.vision.enabled = True
        self.vision.start_urls = ["https://jobvision.ir/sitemap.xml"]
        self.vision.save()
        listing = upsert_listing(self.vision, posting())
        process.return_value.stdout = json.dumps(
            {"postings": [], "expired": [], "errors": ["HTTP 403"]}
        )
        process.return_value.returncode = 1
        collect_source(self.vision.pk)
        self.assertEqual(self.vision.runs.first().status, CrawlRun.Status.FAILED)
        listing.refresh_from_db()
        self.assertTrue(listing.is_active)

    @patch("jobs.tasks.subprocess.run")
    def test_collection_imports_normalized_postings_and_records_history(self, process):
        self.vision.enabled = True
        self.vision.start_urls = ["https://jobvision.ir/sitemap.xml"]
        self.vision.save()
        process.return_value.stdout = json.dumps(
            {
                "postings": [
                    {
                        "url": "https://jobvision.ir/jobs/123/test",
                        "data": {
                            "title": "Developer",
                            "hiringOrganization": {"name": "Example"},
                            "employmentType": "full-time",
                            "description": "<p>Python</p>",
                        },
                    }
                ],
                "expired": [],
                "errors": [],
            }
        )
        process.return_value.returncode = 0
        collect_source(self.vision.pk)
        self.assertEqual(self.vision.runs.first().status, CrawlRun.Status.SUCCESS)
        self.assertEqual(Job.objects.get().employment_type, "full_time")
        self.assertEqual(Job.objects.get().description, "Python")

    @patch("jobs.tasks.subprocess.run")
    def test_disabled_source_does_not_make_requests(self, process):
        collect_source(self.vision.pk)
        process.assert_not_called()

    def test_configured_sources_are_visible_without_listings(self):
        call_command("seed_demo", sources_only=True)
        sources = self.client.get("/api/jobs/facets/").json()["sources"]
        self.assertEqual(
            {source["value"] for source in sources}, {"karboom", "jobvision", "jobinja", "quera"}
        )
        self.assertTrue(all(source["active_jobs"] == 0 for source in sources))

    def test_purge_demo_preserves_real_jobs(self):
        real = upsert_listing(self.vision, posting())
        demo = Source.objects.create(slug="demo", name="Demo", adapter="demo")
        sample = upsert_listing(demo, posting(external_id="sample", url=""))
        self.assertNotEqual(real.job_id, sample.job_id)
        call_command("purge_demo")
        self.assertFalse(Source.objects.filter(adapter="demo").exists())
        self.assertFalse(Job.objects.filter(pk=sample.job_id).exists())
        self.assertTrue(Job.objects.filter(pk=real.job_id).exists())
        self.assertEqual(Listing.objects.count(), 1)


class AdapterTests(TestCase):
    def test_karboom_public_job_links_and_normalization(self):
        response = HtmlResponse(
            url="https://karboom.io/jobs",
            body=b'<a href="/jobs/tehran">City</a><a href="/jobs/rzmoam/example">Job</a><a href="https://other.test/jobs/rzmoam/example">Other</a>',
            encoding="utf-8",
        )
        self.assertEqual(
            list(ADAPTERS["karboom"].discover(response)), ["https://karboom.io/jobs/rzmoam/example"]
        )
        data = normalize_posting(
            "https://karboom.io/jobs/rzmoam/example",
            {
                "title": "Developer",
                "hiringOrganization": {"name": "Example"},
                "employmentType": "FULL_TIME",
            },
            "karboom",
        )
        self.assertEqual(data["external_id"], "rzmoam")
        self.assertEqual(data["employment_type"], "full_time")

    def test_quera_sitemap_and_persian_fields(self):
        response = XmlResponse(
            url="https://quera.org/sitemap_careers.xml",
            body=b"<urlset><url><loc>https://quera.org/magnet/jobs/category/python</loc></url><url><loc>https://quera.org/magnet/jobs/9mq8q</loc></url></urlset>",
            encoding="utf-8",
        )
        self.assertEqual(
            list(ADAPTERS["quera"].discover(response)), ["https://quera.org/magnet/jobs/9mq8q"]
        )
        data = normalize_posting(
            "https://quera.org/magnet/jobs/9mq8q",
            {
                "title": "Developer",
                "hiringOrganization": {"name": "Example"},
                "employmentType": "تمام‌وقت",
                "experienceRequirements": "ارشد (Senior)",
            },
            "quera",
        )
        self.assertEqual(data["external_id"], "9mq8q")
        self.assertEqual(data["employment_type"], "full_time")
        self.assertEqual(data["experience"], "senior")

    def test_source_discovery_only_public_job_links(self):
        response = HtmlResponse(
            url="https://jobinja.ir/jobs",
            body=b'<a href="/companies/acme/jobs/abc/title">Job</a><a href="https://elsewhere.test/jobs/abc">Other</a>',
            encoding="utf-8",
        )
        self.assertEqual(
            list(ADAPTERS["jobinja"].discover(response)),
            ["https://jobinja.ir/companies/acme/jobs/abc/title"],
        )

    def test_sitemap_prefers_recent_postings(self):
        response = XmlResponse(
            url="https://jobvision.ir/sitemap/jobs.xml.gz",
            body=b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://jobvision.ir/jobs/1/old</loc><lastmod>2025-01-01</lastmod></url><url><loc>https://jobvision.ir/jobs/2/new</loc><lastmod>2026-01-01</lastmod></url></urlset>',
            encoding="utf-8",
        )
        self.assertEqual(
            list(ADAPTERS["jobvision"].discover(response)),
            ["https://jobvision.ir/jobs/2/new", "https://jobvision.ir/jobs/1/old"],
        )

    def test_jobposting_jsonld_and_salary_normalization(self):
        raw = {
            "@graph": [
                {
                    "@type": "JobPosting",
                    "title": "Python Developer",
                    "hiringOrganization": {"name": "شركة"},
                    "description": "<p>Build APIs</p>",
                    "employmentType": "FULL_TIME",
                    "experienceRequirements": {"monthsOfExperience": 36},
                    "validThrough": "2027-01-01",
                    "baseSalary": {
                        "currency": "IRR",
                        "value": {
                            "minValue": 400000000,
                            "maxValue": 600000000,
                            "unitText": "MONTH",
                        },
                    },
                }
            ]
        }
        response = HtmlResponse(
            url="https://jobvision.ir/jobs/123/example",
            body=f'<script type="application/ld+json">{json.dumps(raw)}</script>'.encode(),
            encoding="utf-8",
        )
        data = normalize_posting(
            response.url, next(ADAPTERS["jobvision"].postings(response)), "jobvision"
        )
        self.assertEqual(data["salary_min"], 40_000_000)
        self.assertEqual(data["external_id"], "123")
        self.assertEqual(data["description"], "Build APIs")
        self.assertEqual(data["experience"], "mid")
        self.assertEqual(data["valid_through"].hour, 23)
        self.assertEqual(normalize("كاربري ۱۲"), "کاربری 12")

    @patch("collector.runner.requests.get")
    def test_robots_failure_blocks_collection(self, get):
        get.return_value.status_code = 403
        with self.assertRaisesRegex(ValueError, "Robots rules unavailable"):
            run(
                {
                    "adapter": "jobinja",
                    "urls": ["https://jobinja.ir/jobs"],
                    "user_agent": "TorobJobBot",
                    "delay": 3,
                    "limit": 10,
                }
            )
