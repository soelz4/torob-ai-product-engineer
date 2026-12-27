import tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from jobs.models import Job, Source
from jobs.services import upsert_listing

from .models import Application, Resume, SavedJob

User = get_user_model()
PASSWORD = "Harbor-7-Mosaic!2026"
TEST_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


@override_settings(CACHES=TEST_CACHE)
class AccountTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_registration_login_and_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        credentials = {
            "email": "candidate@example.com",
            "password": PASSWORD,
            "full_name": "Candidate",
        }
        self.assertEqual(
            client.post("/api/account/register/", credentials, format="json").status_code, 403
        )
        token = client.get("/api/account/session/").data["csrf_token"]
        result = client.post(
            "/api/account/register/", credentials, format="json", HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(result.status_code, 201, result.data)
        user = User.objects.get(username="candidate@example.com")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(result.data["user"]["full_name"], "Candidate")
        self.assertEqual(client.get("/api/career/profile/").status_code, 200)
        self.assertEqual(
            client.patch(
                "/api/career/profile/", {"headline": "Developer"}, format="json"
            ).status_code,
            403,
        )
        self.assertEqual(
            client.patch(
                "/api/career/profile/",
                {"headline": "Developer"},
                format="json",
                HTTP_X_CSRFTOKEN=result.data["csrf_token"],
            ).status_code,
            200,
        )
        logout = client.post("/api/account/logout/", HTTP_X_CSRFTOKEN=result.data["csrf_token"])
        self.assertEqual(logout.status_code, 200)
        self.assertIsNone(logout.data["user"])
        self.assertEqual(
            client.post("/api/account/login/", credentials, format="json").status_code, 403
        )
        self.assertEqual(
            client.post(
                "/api/account/login/",
                credentials,
                format="json",
                HTTP_X_CSRFTOKEN=logout.data["csrf_token"],
            ).status_code,
            200,
        )

    @override_settings(PASSWORD_RESET_ENABLED=True, PUBLIC_APP_URL="https://jobs.example.com")
    @patch("career.auth_views.send_mail")
    def test_password_reset_token_is_single_use(self, send_mail):
        user = User.objects.create_user(
            username="candidate@example.com", email="candidate@example.com", password=PASSWORD
        )
        response = self.client.post(
            "/api/account/password/reset/", {"email": user.email}, format="json"
        )
        self.assertEqual(response.status_code, 204)
        link = next(
            line for line in send_mail.call_args.args[1].splitlines() if line.startswith("https://")
        )
        query = parse_qs(urlsplit(link).query)
        payload = {
            "uid": query["reset_uid"][0],
            "token": query["reset_token"][0],
            "password": "Another-Strong-Passphrase-2030!",
        }
        self.assertEqual(
            self.client.post(
                "/api/account/password/reset/confirm/", payload, format="json"
            ).status_code,
            204,
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password(payload["password"]))
        self.assertEqual(
            self.client.post(
                "/api/account/password/reset/confirm/", payload, format="json"
            ).status_code,
            400,
        )


@override_settings(CACHES=TEST_CACHE)
class CareerTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        settings = override_settings(MEDIA_ROOT=self.media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.user = User.objects.create_user(
            username="first@example.com", email="first@example.com", password=PASSWORD
        )
        self.other = User.objects.create_user(
            username="second@example.com", email="second@example.com", password=PASSWORD
        )
        self.client.force_login(self.user)
        self.other_client = APIClient()
        self.other_client.force_login(self.other)
        self.source = Source.objects.create(slug="demo", name="Demo", adapter="demo")
        self.job = self.make_job(
            "one", "Python Developer", "تهران", "Python Django backend", "remote"
        )
        self.other_job = self.make_job("two", "Sales Manager", "شیراز", "Business sales", "onsite")

    def make_job(self, identifier, title, location, description, workplace):
        return upsert_listing(
            self.source,
            {
                "external_id": identifier,
                "url": "",
                "company": "Example Co",
                "title": title,
                "description": description,
                "location": location,
                "category": "Software",
                "employment_type": "full_time",
                "experience": "mid",
                "workplace": workplace,
                "salary_min": 40_000_000,
                "salary_max": 65_000_000,
                "published_at": timezone.now(),
                "valid_through": None,
            },
        ).job

    def upload(self, client=None):
        client = client or self.client
        return client.post(
            "/api/career/resumes/",
            {
                "file": SimpleUploadedFile(
                    "resume.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf"
                ),
                "label": "Developer resume",
            },
            format="multipart",
        )

    def test_profile_privacy_and_recommendations(self):
        result = self.client.patch(
            "/api/career/profile/",
            {
                "full_name": "Private name",
                "phone": "012345",
                "skills": ["Python", "python", "Django"],
                "target_role": "Python Developer",
                "preferred_location": "تهران",
                "workplace": "remote",
            },
            format="json",
        )
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(len(result.data["skills"]), 2)
        self.assertEqual(self.other_client.get("/api/career/profile/").data["full_name"], "")
        recommendations = self.client.get("/api/career/recommendations/")
        self.assertEqual(recommendations.status_code, 200, recommendations.data)
        matches = recommendations.data["results"]
        self.assertEqual(matches[0]["id"], self.job.pk)
        self.assertIn("skills", matches[0]["match_reasons"])
        self.assertEqual(matches[0]["match_score"], 100)
        self.assertEqual(self.other_client.get("/api/career/recommendations/").data["count"], 0)

    def test_private_resume_upload_download_and_delete(self):
        self.assertEqual(
            self.client.post(
                "/api/career/resumes/",
                {"file": SimpleUploadedFile("fake.pdf", b"malformed")},
                format="multipart",
            ).status_code,
            400,
        )
        result = self.upload()
        self.assertEqual(result.status_code, 201, result.data)
        resume = Resume.objects.get(pk=result.data["id"])
        self.assertTrue(Path(resume.file.path).exists())
        self.assertNotIn("file", result.data)
        url = f"/api/career/resumes/{resume.pk}/download/"
        self.assertEqual(self.other_client.get(url).status_code, 404)
        self.assertEqual(APIClient().get(url).status_code, 403)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.4\n%%EOF")
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(
                self.client.delete(f"/api/career/resumes/{resume.pk}/").status_code, 204
            )
        self.assertFalse(Path(resume.file.path).exists())

    def test_account_bookmarks_and_application_isolation(self):
        url = f"/api/career/saved/{self.job.pk}/"
        self.assertEqual(self.client.put(url).status_code, 204)
        self.assertEqual(self.client.put(url).status_code, 204)
        self.assertEqual(SavedJob.objects.count(), 1)
        self.assertEqual(self.other_client.get("/api/career/saved/").data["count"], 0)
        imported = self.client.post(
            "/api/career/saved/import/",
            {"ids": [self.job.pk, self.other_job.pk, 999999]},
            format="json",
        )
        self.assertEqual(set(imported.data["saved_ids"]), {self.job.pk, self.other_job.pk})
        resume = self.upload().data["id"]
        other_resume = self.upload(self.other_client).data["id"]
        self.assertEqual(
            self.client.post(
                "/api/career/applications/",
                {"job_id": self.job.pk, "resume_id": other_resume},
                format="json",
            ).status_code,
            400,
        )
        result = self.client.post(
            "/api/career/applications/",
            {"job_id": self.job.pk, "resume_id": resume, "status": "applied"},
            format="json",
        )
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data["title"], self.job.title)
        self.assertEqual(
            self.client.post(
                "/api/career/applications/", {"job_id": self.job.pk}, format="json"
            ).status_code,
            200,
        )
        path = f"/api/career/applications/{result.data['id']}/"
        self.assertEqual(self.other_client.get(path).status_code, 404)
        self.assertEqual(
            self.other_client.patch(path, {"status": "offer"}, format="json").status_code, 404
        )
        offer = self.client.patch(
            path,
            {
                "status": "offer",
                "offer_salary": 70000000,
                "offer_deadline": "2027-01-15",
                "notes": "Private notes",
            },
            format="json",
        )
        self.assertEqual(offer.status_code, 200, offer.data)
        self.assertEqual(offer.data["offer_salary"], 70000000)
        self.assertEqual(self.client.get("/api/career/applications/stats/").data, {"offer": 1})
        self.job.delete()
        preserved = self.client.get(path).data
        self.assertIsNone(preserved["job_id"])
        self.assertEqual(preserved["title"], "Python Developer")

    def test_delete_own_account_cleans_private_data(self):
        resume = Resume.objects.get(pk=self.upload().data["id"])
        self.assertEqual(
            self.client.post(
                "/api/career/applications/", {"job_id": self.job.pk}, format="json"
            ).status_code,
            201,
        )
        user_id = self.user.pk
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(
                "/api/account/delete/", {"password": PASSWORD}, format="json"
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(User.objects.filter(pk=user_id).exists())
        self.assertFalse(Resume.objects.filter(pk=resume.pk).exists())
        self.assertFalse(Path(resume.file.path).exists())
        self.assertFalse(Application.objects.filter(user_id=user_id).exists())
        self.assertTrue(Job.objects.filter(pk=self.job.pk).exists())
