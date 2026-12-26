from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from collector.adapters import ADAPTERS
from jobs.models import Source
from jobs.services import upsert_listing

SAMPLES = [
    (
        "Backend Developer (Python)",
        "Ava Digital",
        "تهران",
        "مهندسی نرم‌افزار",
        "full_time",
        "mid",
        "hybrid",
        45,
        70,
        "Build reliable Python APIs and improve the performance of a growing digital product. Work with Django, PostgreSQL and a small cross-functional team.",
    ),
    (
        "Product Designer",
        "Nava Studio",
        "تهران",
        "طراحی محصول",
        "full_time",
        "mid",
        "onsite",
        35,
        55,
        "Design accessible, thoughtful experiences for a consumer product. Join discovery sessions, prototype ideas and collaborate with engineers.",
    ),
    (
        "مهندس DevOps",
        "ابر روشن",
        "اصفهان",
        "مهندسی نرم‌افزار",
        "full_time",
        "senior",
        "remote",
        65,
        95,
        "مدیریت زیرساخت ابری، اتوماسیون استقرار و بهبود قابلیت اطمینان سامانه‌ها با Docker و Kubernetes.",
    ),
    (
        "Data Analyst",
        "Raha Analytics",
        "تهران",
        "داده و تحلیل",
        "full_time",
        "entry",
        "hybrid",
        25,
        40,
        "Explore business data, build dashboards and turn insights into actionable recommendations. SQL and Python experience is welcome.",
    ),
    (
        "Frontend Developer (React)",
        "Pixel Lab",
        "شیراز",
        "مهندسی نرم‌افزار",
        "contract",
        "mid",
        "remote",
        40,
        60,
        "Create fast, polished interfaces with React, TypeScript and Next.js. Collaborate with product designers on a reusable component library.",
    ),
    (
        "کارشناس منابع انسانی",
        "همراه نو",
        "تهران",
        "منابع انسانی",
        "full_time",
        "entry",
        "onsite",
        20,
        32,
        "همکاری در فرآیند جذب، مصاحبه و بهبود تجربه کارکنان در یک تیم پویا.",
    ),
    (
        "Product Manager",
        "Ava Digital",
        "تهران",
        "مدیریت محصول",
        "full_time",
        "senior",
        "hybrid",
        60,
        85,
        "Own the product roadmap, define success metrics and work closely with engineering and design to ship meaningful improvements.",
    ),
    (
        "کارآموز برنامه‌نویسی",
        "Pixel Lab",
        "شیراز",
        "مهندسی نرم‌افزار",
        "internship",
        "entry",
        "onsite",
        None,
        None,
        "فرصت یادگیری توسعه وب در کنار تیم فنی و مشارکت در پروژه‌های واقعی.",
    ),
    (
        "Digital Marketing Specialist",
        "Nava Studio",
        "مشهد",
        "بازاریابی",
        "part_time",
        "mid",
        "remote",
        22,
        38,
        "Plan and measure digital campaigns, experiment with content and identify growth opportunities.",
    ),
    (
        "QA Engineer",
        "ابر روشن",
        "اصفهان",
        "مهندسی نرم‌افزار",
        "full_time",
        "mid",
        "hybrid",
        35,
        50,
        "Develop automated tests, investigate issues and help maintain the quality of our platform.",
    ),
    (
        "مدیر فروش",
        "همراه نو",
        "تهران",
        "فروش",
        "full_time",
        "lead",
        "onsite",
        50,
        80,
        "هدایت تیم فروش و توسعه ارتباط با مشتریان سازمانی.",
    ),
    (
        "Business Intelligence Engineer",
        "Raha Analytics",
        "مشهد",
        "داده و تحلیل",
        "full_time",
        "senior",
        "remote",
        55,
        85,
        "Design reliable data models and reporting pipelines for better business decisions.",
    ),
]


class Command(BaseCommand):
    help = "Create source configurations and optionally populate clearly labeled fictional sample jobs."

    def add_arguments(self, parser):
        parser.add_argument("--sources-only", action="store_true")

    def handle(self, *args, **options):
        for slug, adapter in ADAPTERS.items():
            Source.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": adapter.name,
                    "adapter": slug,
                    "start_urls": list(adapter.start_urls),
                },
            )
        if options["sources_only"]:
            return
        source, _ = Source.objects.get_or_create(
            slug="demo", defaults={"name": "Demo", "adapter": "demo"}
        )
        now = timezone.now()
        for index, (
            title,
            company,
            location,
            category,
            employment,
            experience,
            workplace,
            low,
            high,
            description,
        ) in enumerate(SAMPLES):
            if source.listings.filter(external_id=f"sample-{index}").exists():
                continue
            upsert_listing(
                source,
                {
                    "external_id": f"sample-{index}",
                    "title": title,
                    "company": company,
                    "location": location,
                    "category": category,
                    "employment_type": employment,
                    "experience": experience,
                    "workplace": workplace,
                    "salary_min": low * 1_000_000 if low else None,
                    "salary_max": high * 1_000_000 if high else None,
                    "description": description,
                    "company_description": "Fictional company profile for the TorobKar demo.",
                    "published_at": now - timedelta(hours=2 + 8 * index),
                    "valid_through": None,
                    "url": "",
                },
            )
        self.stdout.write(self.style.SUCCESS("Demo jobs ready"))
