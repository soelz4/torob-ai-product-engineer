const en = {
  studio: "Career studio",
  studioDesc:
    "Understand a role, assess your evidence and plan your next steps.",
  studioAction: "Career tools",
  insights: "Job insights",
  insightsDesc: "Highlights and skills grounded in the original listing.",
  local: "Local mode",
  model: "Model-assisted",
  providerReady: "AI provider configured",
  providerMissing:
    "Local tools are available. Model access can be configured by the administrator.",
  keyword: "Keyword",
  semantic: "Semantic",
  hybrid: "Hybrid",
  mode: "Search method",
  searchHint:
    "Semantic and hybrid search support related concepts. With a configured embedding provider, your query may be sent to that provider.",
  ranking: "Personalized ranking",
  rankingConsent:
    "Use the configured model for ranking. Send only my target role and listed skills.",
  rankingLocal: "Local relevance",
  relevance: "Text relevance",
  relevanceDesc:
    "Similarity between the text of the listing and your evidence. This is separate from the skill coverage score.",
  rankingDesc:
    "Matches your saved preferences and related job concepts. The match percentage reflects explicit profile criteria.",
  analysisForJob: "Analyze my fit",
  comparisonAction: "Analyze comparison",
  summary: "Summary from listing",
  skills: "Mentioned skills",
  responsibilities: "Responsibilities from listing",
  evidence: "Supporting evidence",
  salaryEstimate: "Comparable salary estimate",
  salaryEstimateDesc:
    "Middle 50% of disclosed salary midpoints from comparable active listings, in monthly toman.",
  insufficientSalary:
    "Insufficient disclosed salary data for a reliable estimate.",
  samples: "Comparable listings",
  cohort: "Cohort",
  category_location: "Same category and location",
  category_location_employment: "Same category, location and employment type",
  category_location_experience: "Same category, location and experience",
  category_location_employment_experience:
    "Same category, location, employment type and experience",
  median: "Median",
  duplicates: "Related vacancies",
  pendingDuplicate: "Possible duplicate",
  confirmedDuplicate: "Reviewed duplicate",
  noEvidence: "No explicit evidence was extracted from this listing.",
  match: "Résumé matching",
  gap: "Skill gap analysis",
  optimize: "Résumé optimization",
  interview: "Interview preparation",
  roadmap: "Career roadmap",
  comparison: "Intelligent comparison",
  matchDesc:
    "Check which mentioned skills have evidence in your profile or résumé.",
  gapDesc: "Identify missing evidence and learning priorities.",
  optimizeDesc: "Improve the structure and relevance of your existing résumé.",
  interviewDesc:
    "Practice questions tied to the selected role. These are preparation prompts.",
  roadmapDesc:
    "Build a plan around your target role and actual job requirements.",
  comparisonDesc:
    "Review two or three vacancies with your own evidence and disclosed details.",
  selectJobs: "Select job",
  selectMultiple: "Select two or three jobs",
  optionalJob: "Select a job (optional)",
  searchJobs: "Find a job by title or company",
  selected: "Selected jobs",
  resume: "Résumé (optional)",
  profileOnly: "Use my saved profile",
  consent:
    "Allow the configured model to receive minimized, redacted excerpts from my profile and selected résumé for this analysis.",
  privacy:
    "Your profile and selected résumé are processed privately. Only opt in if you want to send excerpts to the configured provider.",
  run: "Generate analysis",
  running: "Preparing analysis…",
  pending: "Queued",
  complete: "Ready",
  failed: "Could not complete the analysis. Try again.",
  history: "Recent analyses",
  remove: "Delete analysis",
  removeConfirm: "Delete this analysis from your account?",
  coverage: "Skill evidence coverage",
  coverageDesc:
    "Coverage measures mentions in your own evidence. It does not certify qualification or predict hiring.",
  unreadable:
    "No readable text could be extracted from this file. Results use your saved profile.",
  noResults:
    "No evidence to display. Try selecting a relevant job or updating your profile.",
  resultLanguage:
    "This saved analysis uses another language. Generate a new one in the current language.",
  error: "Could not load intelligence tools.",
  showDetails: "View job",
  optional: "Optional",
  useProfile: "Analysis uses your saved profile and selected résumé.",
};
const fa: typeof en = {
  studio: "استودیو شغلی",
  studioDesc:
    "نقش شغلی را بهتر بشناس، شواهد خودت را بررسی کن و گام‌های بعدی را بساز.",
  studioAction: "ابزارهای شغلی",
  insights: "تحلیل آگهی",
  insightsDesc: "نکات و مهارت‌ها بر اساس متن اصلی آگهی.",
  local: "پردازش محلی",
  model: "با کمک مدل هوشمند",
  providerReady: "سرویس هوش مصنوعی آماده است",
  providerMissing:
    "ابزارهای محلی در دسترس‌اند. مدیر سامانه می‌تواند سرویس مدل را فعال کند.",
  keyword: "کلیدواژه‌ای",
  semantic: "معنایی",
  hybrid: "ترکیبی",
  mode: "روش جستجو",
  searchHint:
    "جستجوی معنایی و ترکیبی مفهوم‌های مرتبط را پیدا می‌کنند. در صورت تنظیم سرویس بردارسازی، عبارت جستجو ممکن است به آن سرویس ارسال شود.",
  ranking: "رتبه‌بندی شخصی",
  rankingConsent:
    "رتبه‌بندی با مدل تنظیم‌شده؛ فقط نقش هدف و مهارت‌های ذکرشده ارسال شوند.",
  rankingLocal: "ارتباط محلی",
  relevance: "ارتباط متنی",
  relevanceDesc: "شباهت متن آگهی با شواهد تو، مستقل از امتیاز پوشش مهارت.",
  rankingDesc:
    "بر اساس ترجیحات ذخیره‌شده و مفهوم‌های مرتبط. درصد تطابق فقط معیارهای صریح پروفایل را نشان می‌دهد.",
  analysisForJob: "بررسی تناسب من",
  comparisonAction: "تحلیل مقایسه",
  summary: "خلاصه از متن آگهی",
  skills: "مهارت‌های ذکرشده",
  responsibilities: "مسئولیت‌ها از متن آگهی",
  evidence: "شواهد پشتیبان",
  salaryEstimate: "برآورد حقوق آگهی‌های مشابه",
  salaryEstimateDesc:
    "پنجاه درصد میانیِ میانگین بازه‌های حقوق اعلام‌شده در آگهی‌های مشابه فعال، به تومان ماهانه.",
  insufficientSalary:
    "اطلاعات حقوقی اعلام‌شده برای برآورد قابل اعتماد کافی نیست.",
  samples: "آگهی مشابه",
  cohort: "گروه مقایسه",
  category_location: "دسته و مکان یکسان",
  category_location_employment: "دسته، مکان و نوع همکاری یکسان",
  category_location_experience: "دسته، مکان و سطح تجربه یکسان",
  category_location_employment_experience:
    "دسته، مکان، نوع همکاری و سطح تجربه یکسان",
  median: "میانه",
  duplicates: "آگهی‌های مرتبط",
  pendingDuplicate: "احتمال تکراری بودن",
  confirmedDuplicate: "تکراری تأییدشده",
  noEvidence: "شاهد صریحی از این آگهی استخراج نشده است.",
  match: "تطبیق رزومه",
  gap: "تحلیل شکاف مهارت",
  optimize: "بهبود رزومه",
  interview: "آمادگی مصاحبه",
  roadmap: "نقشه راه شغلی",
  comparison: "مقایسه هوشمند",
  matchDesc:
    "بررسی کن کدام مهارت‌های ذکرشده در پروفایل یا رزومه‌ات شاهد دارند.",
  gapDesc: "شواهد ناکافی و اولویت‌های یادگیری را پیدا کن.",
  optimizeDesc: "ساختار و ارتباط رزومه موجودت را بهتر کن.",
  interviewDesc:
    "سؤال‌های مرتبط با نقش را تمرین کن. این‌ها پیشنهادهای تمرینی هستند.",
  roadmapDesc: "بر اساس نقش هدف و نیازهای واقعی آگهی‌ها برنامه بساز.",
  comparisonDesc:
    "دو یا سه آگهی را بر اساس شواهد خودت و اطلاعات منتشرشده بررسی کن.",
  selectJobs: "انتخاب شغل",
  selectMultiple: "انتخاب دو یا سه شغل",
  optionalJob: "انتخاب شغل (اختیاری)",
  searchJobs: "جستجوی عنوان شغلی یا شرکت",
  selected: "آگهی‌های انتخاب‌شده",
  resume: "رزومه (اختیاری)",
  profileOnly: "استفاده از پروفایل ذخیره‌شده",
  consent:
    "اجازه می‌دهم گزیده‌های حداقلی و پالایش‌شده پروفایل و رزومه انتخابی برای این تحلیل به مدل تنظیم‌شده ارسال شود.",
  privacy:
    "پروفایل و رزومه انتخابی به‌صورت خصوصی پردازش می‌شوند. ارسال گزیده‌ها به مدل تنها با اجازه خودت انجام می‌شود.",
  run: "ایجاد تحلیل",
  running: "در حال آماده‌سازی تحلیل…",
  pending: "در صف",
  complete: "آماده",
  failed: "تحلیل انجام نشد. دوباره تلاش کن.",
  history: "تحلیل‌های اخیر",
  remove: "حذف تحلیل",
  removeConfirm: "این تحلیل از حساب کاربری حذف شود؟",
  coverage: "پوشش شواهد مهارت",
  coverageDesc:
    "پوشش بر اساس موارد ذکرشده در شواهد خودت است و صلاحیت یا استخدام را تضمین نمی‌کند.",
  unreadable:
    "متن قابل خواندن از این فایل استخراج نشد. نتیجه بر اساس پروفایل است.",
  noResults:
    "شاهدی برای نمایش وجود ندارد. آگهی مرتبط انتخاب کن یا پروفایل را به‌روز کن.",
  resultLanguage:
    "این تحلیل ذخیره‌شده به زبان دیگری است. تحلیل جدیدی به زبان فعلی ایجاد کن.",
  error: "بارگذاری ابزارهای هوشمند ناموفق بود.",
  showDetails: "مشاهده شغل",
  optional: "اختیاری",
  useProfile: "تحلیل از پروفایل ذخیره‌شده و رزومه انتخابی استفاده می‌کند.",
};
export const aiDictionary = { en, fa };
