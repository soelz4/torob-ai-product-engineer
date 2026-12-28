import io
import json
import tempfile
from decimal import Decimal
from unittest.mock import patch
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from career.models import Profile
from career.tests import TEST_CACHE
from jobs.models import Job, Source
from jobs.services import upsert_listing

from .catalog import find_duplicates, index_local, model_extraction, salary_estimate
from .models import VECTOR_SIZE, AnalysisRun, DuplicateCandidate, JobIndex, ProviderUsage
from .provider import ProviderUnavailable, embed, model_key, structured
from .tasks import process_analysis, refresh_models


@override_settings(
    CACHES=TEST_CACHE,
    AI_API_KEY="",
    AI_ALLOW_KEYLESS=False,
    AI_ALLOW_PRIVATE_DATA=False,
    AI_CHAT_MIN_INTERVAL_SECONDS=0,
    AI_EMBEDDING_MIN_INTERVAL_SECONDS=0,
    AI_CHAT_REASONING_EFFORT="",
)
class IntelligenceTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="candidate")
        self.other = get_user_model().objects.create_user(username="other")
        self.client.force_login(self.user)
        self.other_client = APIClient()
        self.other_client.force_login(self.other)
        self.source = Source.objects.create(slug="test", name="Test", adapter="demo")
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        settings = override_settings(MEDIA_ROOT=self.media.name)
        settings.enable()
        self.addCleanup(settings.disable)

    def job(
        self,
        title,
        description="Python Django backend development",
        location="تهران",
        salary=None,
        company="Example",
        category="Software",
    ):
        return upsert_listing(
            self.source,
            {
                "external_id": title,
                "url": "",
                "company": company,
                "title": title,
                "description": description,
                "location": location,
                "category": category,
                "employment_type": "full_time",
                "experience": "mid",
                "workplace": "remote",
                "salary_min": salary,
                "salary_max": salary,
                "published_at": timezone.now(),
                "valid_through": None,
            },
        ).job

    def test_bilingual_vector_and_hybrid_search_with_facets_and_fallback(self):
        job = self.job("Python Developer")
        self.job("Sales Manager", description="Accounting and CRM", location="شیراز")
        for entry in Job.objects.select_related("company"):
            index_local(entry)
        for mode in ("semantic", "hybrid"):
            response = self.client.get(
                "/api/jobs/",
                {
                    "q": "برنامه نویس پایتون",
                    "mode": mode,
                    "location": "تهران",
                    "ordering": "relevance",
                },
            )
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual([item["id"] for item in response.data["results"]], [job.pk])
            self.assertGreater(response.data["results"][0]["semantic_score"], 0)
        keyword = self.client.get("/api/jobs/", {"q": "Python"})
        self.assertEqual(keyword.data["results"][0]["id"], job.pk)
        JobIndex.objects.all().delete()
        fallback = self.client.get("/api/jobs/", {"q": "Python", "mode": "hybrid"})
        self.assertEqual(fallback.data["results"][0]["id"], job.pk)

    def test_personalized_rank_uses_local_concepts_without_sending_profile(self):
        job = self.job("Python Developer")
        index_local(job)
        Profile.objects.create(user=self.user, target_role="برنامه نویس پایتون", skills=["پایتون"])
        with patch("intelligence.provider.requests.post") as post:
            response = self.client.get("/api/career/recommendations/?smart=true")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["results"][0]["id"], job.pk)
            self.assertGreater(response.data["results"][0]["ranking_score"], 0)
            post.assert_not_called()

    def test_extraction_summary_and_salary_no_invented_data(self):
        job = self.job("Python Developer", "Python and Django are required. Build APIs.")
        index_local(job)
        self.assertIsNone(salary_estimate(job)["median"])
        for number in range(5):
            self.job(f"Developer {number}", salary=(number + 1) * 10_000_000)
        self.job("Other location", location="شیراز", salary=500_000_000)
        response = self.client.get(f"/api/ai/jobs/{job.pk}/")
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertEqual(data["salary_estimate"]["sample_count"], 5)
        self.assertEqual(data["salary_estimate"]["median"], 30_000_000)
        self.assertIn("Python", {entry["name"] for entry in data["skills"]})
        self.assertTrue(
            all(line in job.description or line == job.title for line in data["summary"])
        )
        with patch(
            "intelligence.catalog.structured",
            return_value={
                "skills": [
                    {"name": "invented qualification", "line": 0},
                    {"name": "Python", "line": 1},
                ],
                "summary": [1],
                "responsibilities": [2],
            },
        ):
            result = model_extraction(job)
            self.assertNotIn(
                "invented qualification", {entry["name"] for entry in result["skills"]}
            )
            self.assertEqual(result["summary"], ["Python and Django are required."])
        with patch(
            "intelligence.catalog.structured",
            return_value={"skills": [], "summary": [999], "responsibilities": []},
        ):
            with self.assertRaises(ProviderUnavailable):
                model_extraction(job)

    def test_intelligent_duplicates_review_and_group(self):
        first = self.job("Python Developer I")
        second = self.job("Python Developer II")
        index_local(first)
        find_duplicates(index_local(second))
        candidate = DuplicateCandidate.objects.get(primary=first, secondary=second)
        self.assertEqual(candidate.status, "pending")
        self.assertEqual(self.client.get("/api/jobs/").data["count"], 2)
        candidate.status = "confirmed"
        candidate.save()
        self.assertEqual(self.client.get("/api/jobs/").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/jobs/{second.pk}/").status_code, 200)
        self.assertEqual(
            self.client.get("/api/jobs/", {"ids": f"{first.pk},{second.pk}"}).data["count"], 2
        )
        self.assertEqual(
            self.client.get(f"/api/ai/jobs/{first.pk}/").data["duplicates"][0]["status"],
            "confirmed",
        )

    def upload_docx(self, client):
        body = io.BytesIO()
        with ZipFile(body, "w") as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr(
                "word/document.xml",
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Built a Python service using Django. Email person@example.test.</w:t></w:r></w:p></w:body></w:document>',
            )
        result = client.post(
            "/api/career/resumes/",
            {"file": SimpleUploadedFile("resume.docx", body.getvalue()), "label": "CV"},
            format="multipart",
        )
        self.assertEqual(result.status_code, 201, result.data)
        return result.data["id"]

    def test_all_career_tools_with_private_resume_and_fallback(self):
        job = self.job("Backend Developer", "Python and Django, Docker required.")
        second = self.job("Sales Manager", "Sales and CRM")
        Profile.objects.create(
            user=self.user,
            skills=["Python"],
            full_name="Candidate Person",
            target_role="Backend Developer",
        )
        resume = self.upload_docx(self.client)
        other_resume = self.upload_docx(self.other_client)
        self.assertEqual(
            self.client.post(
                "/api/ai/analyses/",
                {"feature": "match", "job_ids": [job.pk], "resume_id": other_resume},
                format="json",
            ).status_code,
            400,
        )
        runs = []
        with (
            patch("intelligence.views.dispatch", side_effect=lambda pk: process_analysis(str(pk))),
            patch("intelligence.analysis.structured") as model,
        ):
            for feature in AnalysisRun.Feature.values:
                ids = [job.pk, second.pk] if feature == "comparison" else [job.pk]
                payload = {
                    "feature": feature,
                    "language": "fa" if feature == "roadmap" else "en",
                    "job_ids": ids,
                    "resume_id": resume,
                    "use_provider": True,
                }
                with self.captureOnCommitCallbacks(execute=True):
                    result = self.client.post("/api/ai/analyses/", payload, format="json")
                self.assertEqual(result.status_code, 201, result.data)
                run = self.client.get(f"/api/ai/analyses/{result.data['id']}/").data
                runs.append(run["id"])
                self.assertEqual(run["status"], "complete", run)
                self.assertEqual(run["result"]["mode"], "local")
                self.assertEqual(run["result"]["resume_state"], "read")
                self.assertTrue(run["result"]["sections"])
                self.assertNotIn("person@example.test", json.dumps(run["result"]))
                if feature == "match":
                    self.assertEqual(run["result"]["matched"], 2)
                    self.assertEqual(run["result"]["total"], 3)
                    again = self.client.post("/api/ai/analyses/", payload, format="json")
                    self.assertEqual(again.status_code, 200)
                    self.assertEqual(again.data["id"], run["id"])
            model.assert_not_called()
        self.assertEqual(self.other_client.get("/api/ai/analyses/").data["count"], 0)
        self.assertEqual(self.other_client.get(f"/api/ai/analyses/{runs[0]}/").status_code, 404)
        self.assertEqual(self.other_client.delete(f"/api/ai/analyses/{runs[0]}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/career/resumes/{resume}/").status_code, 204)
        self.assertEqual(AnalysisRun.objects.count(), 0)

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_EMBEDDING_DIMENSIONS=3,
        AI_EMBEDDING_COST_PER_MILLION=Decimal("0.10"),
        AI_DAILY_REQUEST_LIMIT=2,
    )
    def test_provider_embeddings_cache_meter_budget_and_error(self):
        with patch("intelligence.provider.requests.post") as post:
            response = post.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [
                json.dumps(
                    {"data": [{"embedding": [1, 0, 0]}], "usage": {"prompt_tokens": 30}}
                ).encode()
            ]
            vector = embed("Python", cache_public=True)
            self.assertEqual(len(vector), VECTOR_SIZE)
            self.assertEqual(vector[:3], [1, 0, 0])
            self.assertEqual(embed("Python", cache_public=True), vector)
            self.assertEqual(post.call_count, 1)
            usage = ProviderUsage.objects.get()
            self.assertEqual(usage.input_tokens, 30)
            self.assertEqual(usage.cost_usd, Decimal("0.00000300"))
            self.assertGreaterEqual(usage.latency_ms, 0)
            response.iter_content.return_value = [b'{"data":[{"embedding":[1]}]}']
            with self.assertRaises(ProviderUnavailable):
                embed("invalid")
            with self.assertRaises(ProviderUnavailable):
                embed("over budget")
            self.assertEqual(post.call_count, 2)

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_EMBEDDING_DIMENSIONS=3,
    )
    def test_cloud_vector_search_and_provider_outage(self):
        job = self.job("Python Developer")
        index = index_local(job)
        vector = [1.0, 0.0, 0.0] + [0.0] * (VECTOR_SIZE - 3)
        JobIndex.objects.filter(pk=index.pk).update(
            model_key=model_key("embedding"), model_vector=vector
        )
        with patch("intelligence.search.embed", return_value=vector):
            response = self.client.get(
                "/api/jobs/",
                {"q": "unrelated wording", "mode": "semantic", "ordering": "relevance"},
            )
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["results"][0]["id"], job.pk)
        with patch("intelligence.search.embed", side_effect=ProviderUnavailable("offline")):
            response = self.client.get("/api/jobs/", {"q": "پایتون", "mode": "hybrid"})
            self.assertEqual(response.data["results"][0]["id"], job.pk)

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_ALLOW_PRIVATE_DATA=True,
    )
    def test_opt_in_model_prioritization_is_validated(self):
        job = self.job("Python Developer")
        run = AnalysisRun.objects.create(
            user=self.user,
            feature="match",
            language="en",
            job_ids=[job.pk],
            use_provider=True,
            input_key="test",
        )
        with patch(
            "intelligence.analysis.structured",
            side_effect=lambda feature, instruction, content, schema: {
                "order": list(reversed(range(len(content["actions"]))))
            },
        ):
            process_analysis(str(run.pk))
        run.refresh_from_db()
        self.assertEqual(run.result["mode"], "model")
        run2 = AnalysisRun.objects.create(
            user=self.user,
            feature="match",
            language="en",
            job_ids=[job.pk],
            use_provider=True,
            input_key="test2",
        )
        with patch(
            "intelligence.analysis.structured",
            return_value={"order": [999], "invented": "Invented skills"},
        ):
            process_analysis(str(run2.pk))
        run2.refresh_from_db()
        self.assertEqual(run2.result["mode"], "local")
        self.assertNotIn("Invented skills", str(run2.result))

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_ALLOW_PRIVATE_DATA=True,
        AI_EMBEDDING_DIMENSIONS=3,
    )
    def test_explicit_private_model_ranking(self):
        job = self.job("Python Developer")
        index = index_local(job)
        vector = [1.0, 0.0, 0.0] + [0.0] * (VECTOR_SIZE - 3)
        JobIndex.objects.filter(pk=index.pk).update(
            model_key=model_key("embedding"), model_vector=vector
        )
        Profile.objects.create(
            user=self.user,
            target_role="Python Developer",
            skills=["Python"],
            phone="09123456789",
            full_name="Candidate Person",
        )
        with patch("career.views.embed", return_value=vector) as remote:
            self.client.get("/api/career/recommendations/?smart=true")
            remote.assert_not_called()
            self.client.post("/api/career/recommendations/", {"use_provider": False}, format="json")
            remote.assert_not_called()
            response = self.client.post(
                "/api/career/recommendations/", {"use_provider": True}, format="json"
            )
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["results"][0]["ranking_mode"], "model")
            self.assertEqual(remote.call_args.args[0], "Python Developer Python")
            with override_settings(AI_ALLOW_PRIVATE_DATA=False):
                self.client.post(
                    "/api/career/recommendations/", {"use_provider": True}, format="json"
                )
            self.assertEqual(remote.call_count, 1)

    @override_settings(AI_ENABLED=True, AI_ALLOW_KEYLESS=True, AI_BASE_URL="http://local:11434/v1")
    def test_chat_json_schema_validation_and_failure_usage(self):
        schema = {
            "type": "object",
            "properties": {"order": {"type": "array", "items": {"type": "integer"}}},
            "required": ["order"],
            "additionalProperties": False,
        }
        with patch("intelligence.provider.requests.post") as post:
            response = post.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [
                json.dumps(
                    {
                        "choices": [
                            {
                                "finish_reason": "stop",
                                "message": {"content": json.dumps({"order": [0]})},
                            }
                        ],
                        "usage": {"prompt_tokens": 30, "completion_tokens": 5},
                    }
                ).encode()
            ]
            self.assertEqual(
                structured("test", "Order the evidence.", {"items": ["one"]}, schema),
                {"order": [0]},
            )
            response.iter_content.return_value = [
                json.dumps(
                    {
                        "choices": [
                            {
                                "finish_reason": "stop",
                                "message": {"content": json.dumps({"order": ["fake"]})},
                            }
                        ]
                    }
                ).encode()
            ]
            with self.assertRaises(ProviderUnavailable):
                structured("test", "Order the evidence.", {"items": ["one"]}, schema)
            self.assertEqual(ProviderUsage.objects.order_by("-id").first().status, "invalid_output")

    def test_index_remains_fresh_after_unchanged_collection(self):
        original = self.job("Repeatable", "Python")
        index_local(original)
        listing = original.listings.get()
        posting = {
            "external_id": listing.external_id,
            "url": "",
            "company": original.company.name,
            "title": original.title,
            "description": original.description,
            "location": original.location,
            "category": original.category,
            "employment_type": original.employment_type,
            "experience": original.experience,
            "workplace": original.workplace,
            "salary_min": original.salary_min,
            "salary_max": original.salary_max,
            "published_at": original.published_at,
            "valid_through": None,
        }
        current = upsert_listing(self.source, posting).job
        self.assertEqual(original.updated_at, current.updated_at)

    def test_pdf_text_extraction_and_usage_admin_privacy(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        from career.models import Resume

        from .resumes import read_resume

        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 14 Tf 50 700 Td (Python and Docker) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        content = io.BytesIO()
        writer.write(content)
        response = self.client.post(
            "/api/career/resumes/",
            {
                "file": SimpleUploadedFile(
                    "resume.pdf", content.getvalue(), content_type="application/pdf"
                )
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        text, state = read_resume(Resume.objects.get(pk=response.data["id"]))
        self.assertEqual(state, "read")
        self.assertIn("Python and Docker", text)
        self.assertEqual(self.client.get("/api/ai/usage/").status_code, 403)
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        ProviderUsage.objects.create(
            feature="search",
            provider="local",
            model="test",
            status="ok",
            input_tokens=10,
            output_tokens=0,
            cost_usd=Decimal("0.000001"),
            latency_ms=20,
        )
        ProviderUsage.objects.create(
            feature="search",
            provider="local",
            model="test",
            status="ok",
            input_tokens=15,
            output_tokens=0,
            latency_ms=40,
        )
        usage = self.client.get("/api/ai/usage/")
        self.assertEqual(usage.status_code, 200, usage.data)
        self.assertEqual(usage.data["usage"][0]["requests"], 2)
        self.assertEqual(usage.data["usage"][0]["priced_requests"], 1)
        self.assertEqual(usage.data["usage"][0]["total_input_tokens"], 25)
        self.assertEqual(usage.data["usage"][0]["average_latency_ms"], 30)

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_EMBEDDING_DIMENSIONS=3,
    )
    def test_partial_model_backfill_retains_local_persian_concept_matches(self):
        remote_job = self.job("Sales Manager", description="Sales and CRM")
        local_job = self.job("Python Developer")
        index = index_local(remote_job)
        index_local(local_job)
        vector = [1.0, 0.0, 0.0] + [0.0] * (VECTOR_SIZE - 3)
        JobIndex.objects.filter(pk=index.pk).update(
            model_key=model_key("embedding"), model_vector=vector
        )
        with patch("intelligence.search.embed", return_value=vector):
            response = self.client.get(
                "/api/jobs/", {"q": "پایتون", "mode": "hybrid", "ordering": "relevance"}
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            {row["id"] for row in response.data["results"]}, {remote_job.pk, local_job.pk}
        )

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_CHAT_MODEL="gpt-5-nano",
        AI_CHAT_TOKEN_PARAMETER="max_completion_tokens",
        AI_CHAT_REASONING_EFFORT="minimal",
        AI_CHAT_MIN_INTERVAL_SECONDS=61,
        AI_EMBEDDING_MIN_INTERVAL_SECONDS=21,
        AI_EMBEDDING_DIMENSIONS=3,
    )
    def test_economy_reasoning_and_shared_kind_rate_limits(self):
        schema = {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        }
        with patch("intelligence.provider.requests.post") as post:
            response = post.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [
                json.dumps(
                    {"choices": [{"finish_reason": "stop", "message": {"content": '{"ok":true}'}}]}
                ).encode()
            ]
            self.assertEqual(structured("check", "Return JSON.", {}, schema), {"ok": True})
            payload = post.call_args.kwargs["json"]
            self.assertEqual(payload["reasoning_effort"], "minimal")
            self.assertIn("max_completion_tokens", payload)
            self.assertNotIn("max_tokens", payload)
            with self.assertRaisesMessage(ProviderUnavailable, "rate_limit"):
                structured("check", "Return JSON.", {}, schema)
            response.iter_content.return_value = [b'{"data":[{"embedding":[1,0,0]}]}']
            self.assertEqual(embed("first")[:3], [1, 0, 0])
            with self.assertRaisesMessage(ProviderUnavailable, "rate_limit"):
                embed("second")
            self.assertEqual(post.call_count, 2)
            self.assertEqual(ProviderUsage.objects.count(), 2)

    @override_settings(
        AI_ENABLED=True,
        AI_ALLOW_KEYLESS=True,
        AI_BASE_URL="http://local:11434/v1",
        AI_REMOTE_BATCH_SIZE=1,
    )
    def test_invalid_catalog_result_does_not_block_next_job(self):
        first = index_local(self.job("First Developer"))
        second = index_local(self.job("Second Developer"))
        with (
            patch(
                "intelligence.tasks.enrich_model",
                side_effect=[ProviderUnavailable("invalid_output"), None],
            ) as enrich,
            patch("intelligence.tasks.find_duplicates"),
        ):
            refresh_models()
            refresh_models()
        self.assertEqual([call.args[0].pk for call in enrich.call_args_list], [first.pk, second.pk])

    def test_model_extraction_caps_and_checks_individual_evidence_references(self):
        job = self.job(
            "Python Developer",
            "Python and Django are required. Build APIs. Maintain tests. Work with the team.",
        )
        output = {
            "skills": [{"name": "invented skill", "line": 999}, {"name": "Python", "line": 1}],
            "summary": [999, 1, 2, 3, 4],
            "responsibilities": [2],
        }
        with patch("intelligence.catalog.structured", return_value=output) as call:
            result = model_extraction(job)
        self.assertEqual(len(result["summary"]), 3)
        self.assertTrue(
            all(line in job.description or line == job.title for line in result["summary"])
        )
        self.assertNotIn("invented skill", [item["name"] for item in result["skills"]])
        self.assertEqual(call.call_args.args[2]["lines"][0]["id"], 0)
