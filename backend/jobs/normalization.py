import hashlib
import html
import re
import unicodedata
from datetime import datetime, time
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from parsel import Selector

TRANSLATION = str.maketrans("يكۀة۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "یکهه01234567890123456789")


def normalize(value):
    value = unicodedata.normalize("NFKC", str(value or "")).translate(TRANSLATION)
    value = re.sub(r"[\u200c\u200d\u0640]", " ", value)
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    return " ".join(value.casefold().split())


def text(value, limit=None):
    if not isinstance(value, str):
        return ""
    value = " ".join(Selector(text=f"<div>{value}</div>").xpath("//text()").getall()).strip()
    value = value.replace("\x00", "").translate(str.maketrans("يك", "یک"))
    return value[:limit] if limit else value


def description_text(value, limit=30000):
    """Normalize source HTML (including escaped markup) to readable plain text."""
    if not isinstance(value, str):
        return ""
    # Some structured-data providers return HTML-escaped HTML.
    for _ in range(2):
        decoded = html.unescape(value)
        if decoded == value:
            break
        value = decoded
    value = re.sub(
        r"<\s*(?:br\b[^>]*|/\s*(?:p|div|li|h[1-6]|section|tr)\s*)>",
        "\n",
        value,
        flags=re.IGNORECASE,
    )
    parsed = Selector(text=f"<div>{value}</div>")
    value = " ".join(parsed.xpath("//text()[not(ancestor::script or ancestor::style)]").getall())
    value = "\n".join(" ".join(line.split()) for line in value.splitlines() if line.strip())
    value = value.replace("\x00", "").translate(str.maketrans("يك", "یک"))
    return value[:limit]


def date(value, *, end_of_day=False):
    if not isinstance(value, str):
        return None
    try:
        if day := parse_date(value):
            parsed = datetime.combine(day, time.max if end_of_day else time.min)
        else:
            parsed = parse_datetime(value)
        if parsed and timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed)
        return parsed
    except (ValueError, OverflowError):
        return None


def safe_url(value):
    if isinstance(value, str) and len(value) <= 1000:
        parts = urlsplit(value)
        if parts.scheme in ("https", "http") and parts.netloc:
            return value
    return ""


def fingerprint(company, title, location, employment_type):
    return hashlib.sha256(
        "\x1f".join(map(normalize, (company, title, location, employment_type))).encode()
    ).hexdigest()


def salary_range(data):
    salary = data.get("baseSalary")
    if not isinstance(salary, dict) or str(salary.get("currency", "")).upper() != "IRR":
        return None, None
    value = salary.get("value")
    if not isinstance(value, dict) or str(value.get("unitText", "")).upper() != "MONTH":
        return None, None

    def convert(amount):
        try:
            result = int(Decimal(str(amount)) / 10)
            return result if 0 < result < 10**12 else None
        except (InvalidOperation, ValueError, OverflowError):
            return None

    minimum = convert(value.get("minValue", value.get("value")))
    maximum = convert(value.get("maxValue", value.get("value")))
    if minimum is not None and maximum is not None and minimum > maximum:
        return None, None
    return minimum, maximum


def experience_level(requirement):
    if isinstance(requirement, dict):
        months = requirement.get("monthsOfExperience")
        if isinstance(months, (int, float)) and 0 <= months < 1000:
            if months < 24:
                return "entry"
            if months < 60:
                return "mid"
            return "senior"
    label = normalize(requirement) if isinstance(requirement, str) else ""
    # Quera includes an English level in parentheses after a Persian label.
    if match := re.search(r"\((junior|mid[- ]level|senior|intern|lead)\)$", label):
        label = match.group(1)
    return {
        "entry level": "entry",
        "junior": "entry",
        "intern": "entry",
        "mid level": "mid",
        "mid-level": "mid",
        "senior": "senior",
        "lead": "lead",
        "manager": "lead",
        "تازه کار": "entry",
        "کارشناس": "mid",
        "ارشد": "senior",
        "مدیر": "lead",
        "کارآموز": "entry",
        "جوان": "entry",
        "میدلول": "mid",
    }.get(label, "unknown")


def normalize_posting(url, data, adapter):
    organization = data.get("hiringOrganization") or {}
    if not isinstance(organization, dict):
        return None
    title = text(data.get("title"), 255)
    company = text(organization.get("name"), 255)
    if not title or not company:
        return None
    location = data.get("jobLocation") or {}
    if isinstance(location, list):
        location = location[0] if location else {}
    address = location.get("address", {}) if isinstance(location, dict) else {}
    city = text(address.get("addressLocality"), 150) if isinstance(address, dict) else ""
    employment = data.get("employmentType")
    if isinstance(employment, list):
        employment = employment[0] if employment else ""
    employment_type = {
        "full_time": "full_time",
        "part_time": "part_time",
        "contractor": "contract",
        "contract": "contract",
        "temporary": "contract",
        "intern": "internship",
        "internship": "internship",
        "تمام_وقت": "full_time",
        "پاره_وقت": "part_time",
        "پروژه_ای": "contract",
        "کارآموز": "internship",
        "کارآموزی": "internship",
    }.get(normalize(employment).replace("-", "_").replace(" ", "_"), "unknown")
    workplace = {
        "TELECOMMUTE": "remote",
        "REMOTE": "remote",
        "HYBRID": "hybrid",
        "ONSITE": "onsite",
        "ON_SITE": "onsite",
    }.get(str(data.get("jobLocationType", "")).upper().replace("-", "_"), "unknown")
    minimum, maximum = salary_range(data)
    # A stable platform identifier is preferable to a title or a changing URL slug.
    path = urlsplit(url).path.strip("/").split("/")
    external_id = (
        path[1]
        if adapter == "jobvision" and len(path) > 1
        else path[path.index("jobs") + 1]
        if "jobs" in path and path.index("jobs") + 1 < len(path)
        else hashlib.sha256(url.encode()).hexdigest()
    )
    return {
        "external_id": external_id[:255],
        "url": url[:2000],
        "title": title,
        "company": company,
        "company_website": safe_url(organization.get("sameAs")),
        "description": description_text(data.get("description")),
        "location": city,
        "category": text(data.get("occupationalCategory") or data.get("industry"), 150),
        "employment_type": employment_type,
        "experience": experience_level(data.get("experienceRequirements")),
        "workplace": workplace,
        "salary_min": minimum,
        "salary_max": maximum,
        "published_at": date(data.get("datePosted")),
        "valid_through": date(data.get("validThrough"), end_of_day=True),
    }
