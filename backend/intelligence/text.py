"""Small bilingual concept dictionary and evidence-preserving text utilities."""

import hashlib
import math
import re
from collections import Counter

from jobs.normalization import normalize

from .models import VECTOR_SIZE

SKILLS = {
    "Python": ("python", "پایتون"),
    "Django": ("django", "جنگو", "دجانگو"),
    "JavaScript": ("javascript", "js", "جاوا اسکریپت", "جاوااسکریپت"),
    "TypeScript": ("typescript", "تایپ اسکریپت"),
    "React": ("react", "reactjs", "ری اکت", "ریکت"),
    "Next.js": ("next.js", "nextjs", "نکست"),
    "Node.js": ("node.js", "nodejs", "نود جی اس"),
    "Java": ("java", "جاوا"),
    "C#": ("c#", "سی شارپ"),
    "C++": ("c++", "سی پلاس پلاس"),
    "SQL": ("sql", "اس کیو ال"),
    "PostgreSQL": ("postgresql", "postgres", "پستگرس"),
    "Docker": ("docker", "داکر"),
    "Kubernetes": ("kubernetes", "k8s", "کوبرنتیز"),
    "Git": ("git", "گیت"),
    "Linux": ("linux", "لینوکس"),
    "Redis": ("redis", "ردیس"),
    "REST API": ("rest api", "restful", "rest", "رست"),
    "FastAPI": ("fastapi", "فست ای پی آی"),
    "PHP": ("php", "پی اچ پی"),
    "Laravel": ("laravel", "لاراول"),
    "Go": ("golang", "زبان گو"),
    "HTML": ("html",),
    "CSS": ("css",),
    "Vue": ("vue", "vue.js"),
    "Angular": ("angular", "انگولار"),
    "Excel": ("excel", "اکسل"),
    "Power BI": ("power bi", "پاور بی آی"),
    "Data analysis": ("data analysis", "data analytics", "تحلیل داده", "آنالیز داده"),
    "Machine learning": ("machine learning", "یادگیری ماشین"),
    "NLP": ("nlp", "پردازش زبان طبیعی"),
    "Figma": ("figma", "فیگما"),
    "UI/UX": ("ui/ux", "ux design", "ui design", "طراحی رابط کاربری", "تجربه کاربری"),
    "SEO": ("seo", "سئو", "بهینه سازی موتور جستجو"),
    "Digital marketing": ("digital marketing", "بازاریابی دیجیتال", "دیجیتال مارکتینگ"),
    "Accounting": ("accounting", "حسابداری"),
    "Financial reporting": ("financial reporting", "گزارشگری مالی", "گزارش مالی"),
    "Sales": ("sales", "فروش"),
    "CRM": ("crm", "مدیریت ارتباط با مشتری"),
    "Project management": ("project management", "مدیریت پروژه"),
    "Agile": ("agile", "چابک"),
    "Scrum": ("scrum", "اسکرام"),
    "Customer service": ("customer service", "customer support", "پشتیبانی مشتری", "خدمات مشتریان"),
    "Content writing": ("content writing", "تولید محتوا", "محتوا نویسی"),
    "Photoshop": ("photoshop", "فتوشاپ"),
    "English": ("english", "زبان انگلیسی", "انگلیسی"),
    "Communication": ("communication skills", "مهارت ارتباطی", "مهارت های ارتباطی"),
    "Negotiation": ("negotiation", "مذاکره"),
    "Testing": ("automated testing", "unit testing", "software testing", "تست نرم افزار"),
}
CONCEPTS = {
    **SKILLS,
    "developer": (
        "developer",
        "programmer",
        "software engineer",
        "برنامه نویس",
        "توسعه دهنده",
        "مهندس نرم افزار",
    ),
    "backend": ("backend", "back end", "بک اند", "بکند", "سمت سرور"),
    "frontend": ("frontend", "front end", "فرانت اند", "فرانتند", "سمت کاربر"),
    "remote": ("remote", "work from home", "دورکاری", "دور کار"),
    "designer": ("designer", "طراح", "طراحی"),
    "manager": ("manager", "مدیر", "مدیریت"),
    "senior": ("senior", "ارشد"),
    "junior": ("junior", "entry level", "کارآموز", "مبتدی"),
    "fulltime": ("full time", "full-time", "تمام وقت"),
    "parttime": ("part time", "part-time", "پاره وقت"),
    "legal": ("legal", "lawyer", "حقوقی", "وکیل"),
    "human resources": ("human resources", "hr", "منابع انسانی"),
    "finance": ("finance", "financial", "مالی"),
    "marketing": ("marketing", "بازاریابی"),
    "tehran": ("tehran", "تهران"),
    "shiraz": ("shiraz", "شیراز"),
    "isfahan": ("isfahan", "اصفهان"),
}
STOP = set(
    "the a an and or to in for of with on at is are be as we you our your from by و یا از به در با را که برای این آن است های می یک خود میباشد".split()
)
PATTERNS = {
    name: re.compile(
        r"(?<!\w)(?:" + "|".join(re.escape(normalize(alias)) for alias in aliases) + r")(?!\w)"
    )
    for name, aliases in CONCEPTS.items()
}


def contains(text, phrase):
    normalized = normalize(phrase)
    return bool(
        normalized and re.search(r"(?<!\w)" + re.escape(normalized) + r"(?!\w)", normalize(text))
    )


def concepts(text, skills_only=False):
    value = normalize(text)
    return [
        name
        for name, pattern in PATTERNS.items()
        if (not skills_only or name in SKILLS) and pattern.search(value)
    ]


def local_embedding(text):
    value = normalize(text)[:24000]
    words = [word for word in re.findall(r"[\w+#.]+", value) if len(word) > 1 and word not in STOP]
    features = Counter(f"word:{word}" for word in words)
    for concept in concepts(value):
        features[f"concept:{concept}"] += 8
    vector = [0.0] * VECTOR_SIZE
    for feature, count in features.items():
        index = (
            int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "big")
            % VECTOR_SIZE
        )
        vector[index] += 1 + math.log(count)
    length = math.sqrt(sum(x * x for x in vector))
    return [x / length for x in vector] if length else vector


def excerpts(text, limit=80):
    # All snippets are exact substrings of the original evidence.
    result = []
    for line in re.split(r"\n+|(?<=[.!؟؛])\s+|\s*[•●▪]\s*", text[:24000]):
        line = line.strip()
        while line and len(result) < limit:
            end = min(len(line), 420)
            if end < len(line):
                end = line.rfind(" ", 200, end) if " " in line[200:end] else end
            part = line[:end].strip()
            if part:
                result.append(part)
            line = line[end:].strip()
        if len(result) >= limit:
            break
    return result


def redact(text, names=()):
    for name in names:
        if name and len(name) >= 3:
            text = re.sub(re.escape(name), "[name]", text, flags=re.IGNORECASE)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", text)
    text = re.sub(r"https?://\S+|www\.\S+", "[url]", text, flags=re.I)
    return re.sub(r"(?<!\w)\+?[\d\s().-]{9,}\d(?!\w)", "[number]", text)
