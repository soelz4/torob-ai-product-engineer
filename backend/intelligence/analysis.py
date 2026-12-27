"""Evidence-based career tools with optional model prioritization."""

import math

from django.conf import settings

from career.models import Profile
from career.recommendations import recommended_jobs
from jobs.normalization import normalize
from jobs.querysets import active_jobs

from .catalog import get_extraction, job_text
from .models import AnalysisRun, JobIndex
from .provider import ProviderUnavailable, configured, embed, model_key, structured
from .resumes import read_resume
from .text import concepts, contains, excerpts, local_embedding, redact

ORDER_SCHEMA = {
    "type": "object",
    "properties": {"order": {"type": "array", "items": {"type": "integer"}}},
    "required": ["order"],
    "additionalProperties": False,
}


def phrase(language, en, fa):
    return fa if language == "fa" else en


def item(title, detail, evidence=(), job_id=None):
    return {"title": title, "detail": detail, "evidence": list(evidence), "job_id": job_id}


def section(title, items):
    return {"title": title, "items": items}


def candidate_lines(profile, resume_text):
    values = (
        list(profile.skills)
        + [profile.headline]
        + excerpts(f"{profile.summary}\n{profile.work_history}\n{profile.education}")
        + excerpts(resume_text)
    )
    names = (profile.full_name, profile.user.first_name, profile.user.last_name)
    return [redact(line, names) for line in values if line.strip()][:120]


def find_evidence(skill, lines):
    return next(
        (
            line
            for line in lines
            if contains(line, skill) or skill in concepts(line, skills_only=True)
        ),
        "",
    )


def skills_for(jobs):
    skills = {}
    for job in jobs:
        for entry in get_extraction(job)["skills"]:
            skills.setdefault(normalize(entry["name"]), {**entry, "job_id": job.pk})
    return list(skills.values())[:30]


def fit(skills, lines):
    matched, missing = [], []
    for skill in skills:
        evidence = find_evidence(skill["name"], lines)
        (matched if evidence else missing).append({**skill, "candidate": evidence})
    return matched, missing


def matching(jobs, lines, language, gap_only=False):
    skills = skills_for(jobs)
    matched, missing = fit(skills, lines)
    sections = []
    if not gap_only:
        sections.append(
            section(
                phrase(language, "Evidence found", "شواهد موجود"),
                [
                    item(
                        skill["name"],
                        phrase(
                            language,
                            "Mentioned in your profile or selected résumé.",
                            "در پروفایل یا رزومه انتخابی ذکر شده است.",
                        ),
                        [skill["evidence"], skill["candidate"]],
                        skill["job_id"],
                    )
                    for skill in matched
                ],
            )
        )
    sections.append(
        section(
            phrase(language, "Skills with no matching evidence", "مهارت‌های بدون شاهد کافی"),
            [
                item(
                    skill["name"],
                    phrase(
                        language,
                        f"If you already know {skill['name']}, add a real example. Otherwise, practice it with a small project.",
                        f"اگر {skill['name']} را بلدی، یک نمونه واقعی اضافه کن. در غیر این صورت با پروژه‌ای کوچک تمرین کن.",
                    ),
                    [skill["evidence"]],
                    skill["job_id"],
                )
                for skill in missing
            ],
        )
    )
    return sections, len(matched), len(skills)


def optimization(jobs, lines, language):
    matched, missing = fit(skills_for(jobs), lines)
    actions = [
        item(
            skill["name"],
            phrase(
                language,
                "Make this real experience easy to find. Keep the original facts and add an outcome only if you can verify it.",
                "این تجربه واقعی را خواناتر کن. فقط نتیجه‌ای را اضافه کن که بتوانی تأییدش کنی.",
            ),
            [skill["candidate"], skill["evidence"]],
            skill["job_id"],
        )
        for skill in matched[:8]
    ]
    actions.extend(
        item(
            skill["name"],
            phrase(
                language,
                "Check whether you have a genuine example for this skill before adding it.",
                "قبل از اضافه کردن این مهارت، وجود نمونه واقعی را بررسی کن.",
            ),
            [skill["evidence"]],
            skill["job_id"],
        )
        for skill in missing[:5]
    )
    actions.extend(
        [
            item(
                phrase(language, "Readable structure", "ساختار خوانا"),
                phrase(
                    language,
                    "Use clear headings for experience, education and skills; keep dates and titles accurate.",
                    "برای تجربه، تحصیلات و مهارت‌ها عنوان مشخص بگذار؛ تاریخ‌ها و عنوان‌های واقعی را حفظ کن.",
                ),
            ),
            item(
                phrase(language, "Evidence of impact", "شواهد اثرگذاری"),
                phrase(
                    language,
                    "For recent work, describe the task, your contribution and the actual outcome. Use numbers only when known.",
                    "برای تجربه اخیر، وظیفه، نقش خودت و نتیجه واقعی را توضیح بده. فقط اعداد واقعی را بیاور.",
                ),
            ),
            item(
                phrase(language, "Tailor to the role", "هماهنگی با شغل"),
                phrase(
                    language,
                    "Move relevant existing evidence higher in the résumé. Remove repetition and keep contact details private.",
                    "شواهد مرتبط موجود را در ابتدای رزومه بیاور. تکرارها را حذف و اطلاعات تماس را خصوصی نگه دار.",
                ),
            ),
        ]
    )
    return [section(phrase(language, "Résumé improvements", "پیشنهادهای بهبود رزومه"), actions)]


def interview(jobs, lines, language):
    questions = [
        item(
            phrase(
                language,
                f"How would you demonstrate {skill['name']}?",
                f"چطور مهارت {skill['name']} را نشان می‌دهی؟",
            ),
            phrase(
                language,
                "Practice explaining a real example, your approach, trade-offs and outcome.",
                "شرح یک مثال واقعی، روش کار، انتخاب‌ها و نتیجه را تمرین کن.",
            ),
            [skill["evidence"]]
            + ([evidence] if (evidence := find_evidence(skill["name"], lines)) else []),
            skill["job_id"],
        )
        for skill in skills_for(jobs)[:10]
    ]
    questions.extend(
        [
            item(
                phrase(
                    language, "Tell me about a difficult project.", "درباره یک پروژه دشوار بگو."
                ),
                phrase(
                    language,
                    "Prepare a genuine situation, task, action and result (STAR).",
                    "یک موقعیت، وظیفه، اقدام و نتیجه واقعی با روش STAR آماده کن.",
                ),
            ),
            item(
                phrase(
                    language,
                    "What would you clarify with the hiring team?",
                    "چه مواردی را از تیم استخدام می‌پرسی؟",
                ),
                phrase(
                    language,
                    "Ask about responsibilities, success measures, work arrangement and compensation if undisclosed.",
                    "درباره مسئولیت‌ها، معیار موفقیت، نحوه همکاری و حقوق اعلام‌نشده سؤال کن.",
                ),
            ),
        ]
    )
    return [section(phrase(language, "Practice questions", "سؤال‌های تمرینی"), questions)]


def roadmap(jobs, profile, lines, language):
    _, missing = fit(skills_for(jobs), lines)
    targets = missing[:8]
    plan = [
        item(
            skill["name"],
            phrase(
                language,
                f"Study the fundamentals of {skill['name']}; practice with a small relevant project; document your actual result.",
                f"مبانی {skill['name']} را یاد بگیر؛ با یک پروژه کوچک مرتبط تمرین کن؛ نتیجه واقعی را مستند کن.",
            ),
            [skill["evidence"]],
            skill["job_id"],
        )
        for skill in targets
    ]
    if not plan:
        plan.append(
            item(
                phrase(language, "Define a target role", "هدف شغلی را مشخص کن"),
                phrase(
                    language,
                    "Review a real listing and identify its stated skills. Build a portfolio example with the skills you can demonstrate.",
                    "یک آگهی واقعی را بررسی کن و مهارت‌های ذکرشده را مشخص کن. با مهارت‌های قابل ارائه نمونه‌کار بساز.",
                ),
            )
        )
    return [
        section(phrase(language, "Learning priorities", "اولویت‌های یادگیری"), plan),
        section(
            phrase(language, "Next milestones", "گام‌های بعدی"),
            [
                item(
                    phrase(language, "Build evidence", "ساخت شواهد"),
                    phrase(
                        language,
                        "Finish one project for the target role and write a short account of your real contribution.",
                        "یک پروژه برای نقش هدف انجام بده و نقش واقعی خودت را کوتاه بنویس.",
                    ),
                ),
                item(
                    phrase(language, "Apply and review", "درخواست و بازبینی"),
                    phrase(
                        language,
                        "Update your résumé, track relevant applications and revisit your skill gaps after interviews.",
                        "رزومه‌ات را به‌روز کن، درخواست‌های مرتبط را پیگیری کن و پس از مصاحبه مهارت‌ها را بازبینی کن.",
                    ),
                ),
            ],
        ),
    ]


def comparison(jobs, lines, language):
    items = []
    for job in jobs:
        skills = skills_for([job])
        matched, _ = fit(skills, lines)
        minimum = (
            str(job.salary_min)
            if job.salary_min is not None
            else phrase(language, "undisclosed", "اعلام نشده")
        )
        maximum = (
            str(job.salary_max)
            if job.salary_max is not None
            else phrase(language, "undisclosed", "اعلام نشده")
        )
        detail = phrase(
            language,
            f"Skill mentions evidenced: {len(matched)}/{len(skills)}. Location: {job.location or 'undisclosed'}. Monthly pay (toman): minimum {minimum}; maximum {maximum}.",
            f"شواهد مهارت: {len(matched)}/{len(skills)}. مکان: {job.location or 'اعلام نشده'}. حقوق ماهانه (تومان): حداقل {minimum}، حداکثر {maximum}.",
        )
        items.append(
            item(
                f"{job.title} · {job.company.name}",
                detail,
                [entry["evidence"] for entry in matched[:5]],
                job.pk,
            )
        )
    return [
        section(phrase(language, "Side-by-side evidence", "مقایسه بر اساس شواهد"), items),
        section(
            phrase(language, "Decision checklist", "چک‌لیست تصمیم"),
            [
                item(
                    phrase(language, "Clarify unknowns", "موارد نامشخص را بررسی کن"),
                    phrase(
                        language,
                        "Confirm salary, contract, location and actual responsibilities with the employer before deciding.",
                        "پیش از تصمیم، حقوق، قرارداد، مکان و مسئولیت‌های واقعی را با کارفرما بررسی کن.",
                    ),
                )
            ],
        ),
    ]


def prioritize(sections, feature, language):
    # The model can prioritize existing actions only. All displayed text and facts are server-generated.
    candidates = [
        (si, ii, entry)
        for si, group in enumerate(sections)
        for ii, entry in enumerate(group["items"])
    ]
    if not candidates:
        return False
    output = structured(
        "career_priority",
        "Return the indices of supplied actions in your recommended priority order, each exactly once. Do not write new claims or suggestions. Use the evidence and role context to prioritize.",
        {
            "feature": feature,
            "language": language,
            "actions": [
                {
                    "id": i,
                    "title": entry["title"],
                    "detail": entry["detail"],
                    "evidence": [redact(e) for e in entry["evidence"]],
                }
                for i, (_, _, entry) in enumerate(candidates)
            ],
        },
        ORDER_SCHEMA,
    )
    order = output.get("order")
    if (
        set(output) != {"order"}
        or not isinstance(order, list)
        or len(order) != len(candidates)
        or any(type(i) is not int for i in order)
        or set(order) != set(range(len(candidates)))
    ):
        raise ProviderUnavailable("invalid_output")
    for si, group in enumerate(sections):
        group["items"] = [candidates[i][2] for i in order if candidates[i][0] == si]
    return True


def text_relevance(jobs, lines, use_provider):
    if not jobs or not lines:
        return []
    text = " ".join(lines)[:6000]
    local = local_embedding(text)
    if not any(local):
        return []
    indexes = {
        index.job_id: index
        for index in JobIndex.objects.filter(job_id__in=[job.pk for job in jobs])
    }
    key = model_key("embedding")
    vector = None
    if (
        use_provider
        and settings.AI_ALLOW_PRIVATE_DATA
        and key
        and any(
            index.model_key == key and index.model_vector is not None for index in indexes.values()
        )
    ):
        try:
            vector = embed(text, feature="resume_relevance")
        except ProviderUnavailable:
            pass
    result = []
    for job in jobs:
        index = indexes.get(job.pk)
        fresh = index and index.source_updated_at == job.updated_at
        if (
            vector is not None
            and fresh
            and index.model_key == key
            and index.model_vector is not None
        ):
            candidate, document, mode = vector, index.model_vector, "model"
        else:
            candidate, document, mode = (
                local,
                index.local_vector if fresh else local_embedding(job_text(job)),
                "local",
            )
        length = math.sqrt(sum(x * x for x in candidate) * sum(y * y for y in document))
        score = (
            sum(x * y for x, y in zip(candidate, document, strict=True)) / length if length else 0
        )
        result.append(
            {
                "job_id": job.pk,
                "title": job.title,
                "score": round(max(0, min(1, score)) * 100),
                "mode": mode,
            }
        )
    return result


def build_analysis(run):
    profile = Profile.objects.filter(user=run.user).first() or Profile(user=run.user)
    jobs = list(active_jobs().filter(pk__in=run.job_ids).select_related("company"))
    if len(jobs) != len(run.job_ids):
        raise ValueError("job_unavailable")
    if run.feature == AnalysisRun.Feature.ROADMAP and not jobs:
        jobs = list(recommended_jobs(profile, smart=True)[:3])
    resume_text, resume_state = read_resume(run.resume)
    language = run.language
    lines = candidate_lines(profile, resume_text)
    matched = total = None
    if run.feature in (AnalysisRun.Feature.MATCH, AnalysisRun.Feature.GAP):
        sections, matched, total = matching(
            jobs, lines, language, run.feature == AnalysisRun.Feature.GAP
        )
    elif run.feature == AnalysisRun.Feature.OPTIMIZE:
        sections = optimization(jobs, lines, language)
    elif run.feature == AnalysisRun.Feature.INTERVIEW:
        sections = interview(jobs, lines, language)
    elif run.feature == AnalysisRun.Feature.ROADMAP:
        sections = roadmap(jobs, profile, lines, language)
    else:
        sections = comparison(jobs, lines, language)
    relevance = (
        text_relevance(jobs, lines, run.use_provider)
        if run.feature
        in (AnalysisRun.Feature.MATCH, AnalysisRun.Feature.GAP, AnalysisRun.Feature.COMPARISON)
        else []
    )
    mode = "model" if any(entry["mode"] == "model" for entry in relevance) else "local"
    if run.use_provider and settings.AI_ALLOW_PRIVATE_DATA and configured("chat"):
        try:
            if prioritize(sections, run.feature, language):
                mode = "model"
        except ProviderUnavailable:
            pass
    return {
        "mode": mode,
        "resume_state": resume_state,
        "matched": matched,
        "total": total,
        "score": round(100 * matched / total) if total else None,
        "sections": sections,
        "relevance": relevance,
        "jobs": [{"id": job.pk, "title": job.title} for job in jobs],
    }
