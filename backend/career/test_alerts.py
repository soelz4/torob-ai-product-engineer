from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from jobs.models import Job, Source
from jobs.services import upsert_listing

from .alerts import scan_application_reminders, scan_saved_search
from .models import Application, CareerAlert, SavedSearch
from .tests import TEST_CACHE


@override_settings(CACHES=TEST_CACHE)
class AlertTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="candidate")
        self.other = User.objects.create_user(username="other")
        self.client.force_login(self.user)
        self.other_client = APIClient()
        self.other_client.force_login(self.other)
        self.source = Source.objects.create(slug="test", name="Test", adapter="demo")
        self.search_url = "/api/career/searches/"
        self.alert_url = "/api/career/alerts/"

    def job(self, external_id, title, workplace="remote", expired=False):
        return upsert_listing(
            self.source,
            {
                "external_id": external_id,
                "url": "",
                "company": "Example",
                "title": title,
                "description": title,
                "location": "تهران",
                "category": "Software",
                "employment_type": "full_time",
                "experience": "mid",
                "workplace": workplace,
                "salary_min": 40_000_000,
                "salary_max": 65_000_000,
                "published_at": timezone.now(),
                "valid_through": timezone.now() - timedelta(days=1) if expired else None,
            },
        ).job

    def save_search(self, **filters):
        response = self.client.post(
            self.search_url, {"name": "My search", "filters": filters}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        return SavedSearch.objects.get(pk=response.data["id"])

    def test_search_matching_and_idempotent_inbox(self):
        old = self.job("old", "Python Developer")
        search = self.save_search(
            q="Python", workplace="remote", source="test", salary_min="50000000"
        )
        match = self.job("new", "Python Engineer")
        self.job("different", "Python Manager", workplace="onsite")
        self.job("expired", "Python Intern", expired=True)
        self.job("unrelated", "Sales Manager")
        scan_saved_search(search.pk)
        scan_saved_search(search.pk)
        alerts = self.client.get(self.alert_url).data
        self.assertEqual(alerts["count"], 1)
        alert = alerts["results"][0]
        self.assertEqual(alert["job_id"], match.pk)
        self.assertEqual(alert["saved_search_id"], search.pk)
        self.assertIsNone(alert["read_at"])
        self.assertEqual(self.client.get(self.alert_url + "unread-count/").data, {"count": 1})
        self.assertEqual(self.other_client.get(self.alert_url).data["count"], 0)
        self.assertEqual(
            self.other_client.post(f"{self.alert_url}{alert['id']}/read/").status_code, 404
        )
        self.assertEqual(self.other_client.get(f"{self.search_url}{search.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"{self.alert_url}{alert['id']}/read/").status_code, 204)
        self.assertEqual(self.client.get(self.alert_url + "?read_at__isnull=true").data["count"], 0)
        self.assertEqual(self.client.post(self.alert_url + "read-all/").status_code, 204)
        self.assertFalse(CareerAlert.objects.filter(job=old).exists())
        match.delete()
        alert = self.client.get(self.alert_url).data["results"][0]
        self.assertIsNone(alert["job_id"])
        self.assertEqual(alert["title"], "Python Engineer")

    def test_filters_and_alert_reset(self):
        self.assertEqual(APIClient().get(self.search_url).status_code, 403)
        for filters in (
            {"ids": "1"},
            {"workplace": "invalid"},
            {"company": "999999999999999999999"},
            {"salary_min": "5", "salary_max": "1"},
        ):
            response = self.client.post(
                self.search_url, {"name": "Invalid", "filters": filters}, format="json"
            )
            self.assertEqual(response.status_code, 400, response.data)
        search = self.save_search(q="Python")
        self.assertEqual(
            self.client.post(
                self.search_url, {"name": search.name, "filters": {}}, format="json"
            ).status_code,
            400,
        )
        path = f"{self.search_url}{search.pk}/"
        self.assertEqual(
            self.other_client.patch(path, {"name": "Changed"}, format="json").status_code, 404
        )
        self.assertEqual(
            self.client.patch(path, {"alerts_enabled": False}, format="json").status_code, 200
        )
        self.job("paused", "Python during pause")
        scan_saved_search(search.pk)
        self.assertFalse(CareerAlert.objects.exists())
        self.client.patch(path, {"alerts_enabled": True}, format="json")
        scan_saved_search(search.pk)
        self.assertFalse(CareerAlert.objects.exists())
        self.job("resumed", "Python after resuming")
        scan_saved_search(search.pk)
        search.refresh_from_db()
        self.assertEqual(CareerAlert.objects.count(), 1)
        checked = search.last_checked_at
        self.client.patch(
            path,
            {"name": "Renamed", "filters": {"q": "Python", "ordering": "salary"}},
            format="json",
        )
        search.refresh_from_db()
        self.assertEqual(search.last_checked_at, checked)
        self.client.patch(path, {"filters": {"q": "Sales"}}, format="json")
        search.refresh_from_db()
        self.assertIsNone(search.last_checked_at)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(CareerAlert.objects.count(), 1)

    def test_due_reminders_only_once_and_private(self):
        today = timezone.localdate()
        offer = Application.objects.create(
            user=self.user,
            title="Developer",
            company_name="Example",
            status="offer",
            follow_up_on=today,
            offer_deadline=today,
        )
        Application.objects.create(
            user=self.user,
            title="Rejected",
            company_name="Example",
            status="rejected",
            follow_up_on=today,
            offer_deadline=today,
        )
        Application.objects.create(
            user=self.other,
            title="Future",
            company_name="Example",
            status="offer",
            offer_deadline=today + timedelta(days=1),
        )
        scan_application_reminders()
        scan_application_reminders()
        self.assertEqual(
            set(CareerAlert.objects.values_list("kind", flat=True)), {"follow_up", "offer_deadline"}
        )
        self.assertEqual(CareerAlert.objects.count(), 2)
        self.assertEqual(self.other_client.get(self.alert_url).data["count"], 0)
        self.assertEqual(self.client.post(self.alert_url + "read-all/").status_code, 204)
        self.assertEqual(self.client.get(self.alert_url + "unread-count/").data, {"count": 0})
        offer.follow_up_on = today - timedelta(days=1)
        offer.save(update_fields=["follow_up_on"])
        scan_application_reminders()
        self.assertEqual(self.client.get(self.alert_url + "unread-count/").data, {"count": 1})
        self.user.delete()
        self.assertFalse(CareerAlert.objects.exists())
        self.assertFalse(SavedSearch.objects.exists())
        self.assertEqual(Job.objects.count(), 0)
