"use client";

import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Bookmark,
  BriefcaseBusiness,
  ChevronDown,
  CircleDot,
  Globe,
  MapPin,
  Moon,
  Radar,
  Scale,
  Search,
  SlidersHorizontal,
  Sun,
  X,
} from "lucide-react";
import JobCard from "@/components/job-card";
import FilterPanel from "@/components/filters";
import JobDetails from "@/components/job-details";
import Comparison from "@/components/comparison";
import { choice, dictionary, number } from "@/lib/i18n";
import { useStoredValue } from "@/lib/storage";
import {
  emptyFilters,
  type Company,
  type Facets,
  type Filters,
  type Job,
  type JobPage,
  type Language,
} from "@/lib/types";

async function getJSON<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal, cache: "no-store" });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
function parseIds(raw: string): number[] {
  try {
    const data: unknown = JSON.parse(raw);
    return Array.isArray(data)
      ? data.filter((id): id is number => Number.isSafeInteger(id) && id > 0)
      : [];
  } catch {
    return [];
  }
}
const NO_IDS: number[] = [];

export default function Home() {
  const [storedLanguage, setLanguage] = useStoredValue(
    "torobjob-language",
    "fa",
  );
  const language: Language = storedLanguage === "en" ? "en" : "fa";
  const [theme, setTheme] = useStoredValue("torobjob-theme", "light");
  const [savedRaw, setSavedRaw] = useStoredValue("torobjob-saved", "[]");
  const savedIds = useMemo(() => parseIds(savedRaw), [savedRaw]);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [view, setView] = useState<"explore" | "saved" | "compare">("explore");
  const [draft, setDraft] = useState("");
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const [page, setPage] = useState(1);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [data, setData] = useState<JobPage | null>(null);
  const [selectedData, setSelectedData] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [filterOpen, setFilterOpen] = useState(false);
  const [openJob, setOpenJob] = useState<Job | null>(null);
  const [company, setCompany] = useState<Company | null>(null);
  const t = dictionary[language];
  const selectedIds =
    view === "saved" ? savedIds : view === "compare" ? compareIds : NO_IDS;
  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "fa" ? "rtl" : "ltr";
    document.documentElement.dataset.theme = theme;
  }, [language, theme]);
  useEffect(() => {
    const controller = new AbortController();
    getJSON<Facets>("/api/jobs/facets/", controller.signal)
      .then(setFacets)
      .catch(() => undefined);
    return () => controller.abort();
  }, [refresh]);
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setFailed(false);
      try {
        if (view === "explore") {
          const params = new URLSearchParams({
            page: String(page),
            page_size: "10",
          });
          for (const [key, value] of Object.entries(filters))
            if (value) params.set(key, value);
          const result = await getJSON<JobPage>(
            `/api/jobs/?${params}`,
            controller.signal,
          );
          setData(result);
        } else {
          const batches = [];
          for (let index = 0; index < selectedIds.length; index += 50) {
            batches.push(selectedIds.slice(index, index + 50));
          }
          const results = await Promise.all(
            batches.map((ids) =>
              getJSON<JobPage>(
                `/api/jobs/?ids=${ids.join(",")}&page_size=50`,
                controller.signal,
              ),
            ),
          );
          const byId = new Map(
            results
              .flatMap((result) => result.results)
              .map((job) => [job.id, job]),
          );
          setSelectedData(
            selectedIds.flatMap((id) => {
              const job = byId.get(id);
              return job ? [job] : [];
            }),
          );
        }
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 120);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filters, page, refresh, view, selectedIds]);
  const changeFilter = (key: keyof Filters, value: string) => {
    setFilters((previous) => ({ ...previous, [key]: value }));
    setPage(1);
  };
  const reset = () => {
    setFilters(emptyFilters);
    setDraft("");
    setPage(1);
  };
  const toggleSave = (id: number) =>
    setSavedRaw(
      JSON.stringify(
        savedIds.includes(id)
          ? savedIds.filter((value) => value !== id)
          : [...savedIds, id],
      ),
    );
  const toggleCompare = (id: number) =>
    setCompareIds((previous) =>
      previous.includes(id)
        ? previous.filter((value) => value !== id)
        : previous.length < 3
          ? [...previous, id]
          : previous,
    );
  const showJob = (job: Job) => {
    setOpenJob(job);
    setCompany(null);
  };
  const showCompany = async () => {
    if (!openJob) return;
    try {
      const result = await getJSON<Company>(
        `/api/companies/${openJob.company.id}/`,
      );
      setCompany(result);
    } catch {
      setCompany(openJob.company);
    }
  };
  const activeFilters = Object.entries(filters).filter(
    ([key, value]) => value && key !== "ordering",
  );
  const jobs = view === "explore" ? data?.results || [] : selectedData;
  const count = view === "explore" ? data?.count || 0 : selectedData.length;
  const nav = (key: typeof view, Icon: typeof Search, badge?: number) => (
    <button
      className={`nav-link ${view === key ? "active" : ""}`}
      onClick={() => setView(key)}
      aria-current={view === key ? "page" : undefined}
    >
      <Icon size={18} />
      <span>{t[key]}</span>
      {!!badge && <span className="nav-count">{number(badge, language)}</span>}
    </button>
  );
  return (
    <div className="site-shell">
      <header className="site-header">
        <div className="header-inner">
          <button
            className="brand"
            onClick={() => {
              setView("explore");
              reset();
            }}
            aria-label="TorobJob"
          >
            <span className="brand-mark">
              <Radar size={27} strokeWidth={2.2} />
            </span>
            <span className="brand-word">
              {language === "fa" ? "ترب‌جاب" : "TorobJob"}
              <small>{language === "fa" ? "TorobJob" : "ترب‌جاب"}</small>
            </span>
          </button>
          <nav aria-label={t.explore}>
            {nav("explore", Search)}
            {nav("saved", Bookmark, savedIds.length)}
            {nav("compare", Scale, compareIds.length)}
          </nav>
          <div className="header-controls">
            <button
              className="language-button"
              onClick={() => setLanguage(language === "fa" ? "en" : "fa")}
            >
              <Globe size={18} />
              {t.language}
            </button>
            <button
              className="icon-button theme-button"
              aria-label={t.theme}
              title={t.theme}
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            >
              {theme === "dark" ? <Sun size={20} /> : <Moon size={20} />}
            </button>
          </div>
        </div>
      </header>
      <main className="main-container">
        {view === "explore" && (
          <>
            <section className="hero">
              <div className="hero-decoration">
                <div />
                <div />
                <div />
                <Radar size={230} strokeWidth={0.45} />
              </div>
              <div className="hero-content">
                <div className="hero-label">
                  <CircleDot size={15} />
                  {t.heroLabel}
                </div>
                <h1>{t.heroTitle}</h1>
                <p>{t.heroDesc}</p>
                <form
                  className="search-form"
                  onSubmit={(event) => {
                    event.preventDefault();
                    changeFilter("q", draft.trim());
                  }}
                >
                  <label className="query-input">
                    <Search size={21} />
                    <input
                      aria-label={t.searchPlaceholder}
                      placeholder={t.searchPlaceholder}
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                    />
                  </label>
                  <label className="location-input">
                    <MapPin size={19} />
                    <select
                      aria-label={t.location}
                      value={filters.location}
                      onChange={(event) =>
                        changeFilter("location", event.target.value)
                      }
                    >
                      <option value="">{t.allLocations}</option>
                      {facets?.locations.map((location) => (
                        <option key={location} value={location}>
                          {location}
                        </option>
                      ))}
                    </select>
                    <ChevronDown size={16} />
                  </label>
                  <button
                    className="primary-button search-button"
                    type="submit"
                  >
                    <Search size={18} />
                    {t.search}
                  </button>
                </form>
              </div>
              <div className="hero-stats">
                <span>
                  <span className="live-dot" />
                  {facets ? number(facets.total, language) : "—"} {t.activeJobs}
                </span>
                <span className="stat-divider" />
                <span className="hero-source-list">
                  {t.sources}:
                  {facets?.sources
                    .filter((source) => source.value !== "demo")
                    .map((source) => (
                      <strong
                        key={source.value}
                        className={
                          source.enabled ? "connected-source" : "paused-source"
                        }
                      >
                        {source.label} ({number(source.active_jobs, language)})
                      </strong>
                    ))}
                </span>
              </div>
            </section>
            {facets?.sources.some((source) => source.value === "demo") && (
              <div className="demo-notice">
                <span className="demo-pill">{t.demo}</span>
                <span>{t.demoNotice}</span>
              </div>
            )}
          </>
        )}
        <div className={`workspace ${view !== "explore" ? "no-sidebar" : ""}`}>
          {view === "explore" && (
            <>
              <FilterPanel
                language={language}
                filters={filters}
                facets={facets}
                onChange={changeFilter}
                onClear={reset}
                open={filterOpen}
                onClose={() => setFilterOpen(false)}
              />
              {filterOpen && (
                <button
                  className="filter-overlay"
                  onClick={() => setFilterOpen(false)}
                  aria-label={t.close}
                />
              )}
            </>
          )}
          <section className="results" aria-busy={loading}>
            <div className="results-heading">
              <div>
                <h1>{view === "explore" ? t.resultTitle : t[view]}</h1>
                <p>
                  {view === "explore"
                    ? t.resultDesc
                    : view === "saved"
                      ? t.savedDesc
                      : t.compareDesc}
                </p>
              </div>
              {view === "compare" && compareIds.length > 0 && (
                <button
                  className="text-button"
                  onClick={() => setCompareIds([])}
                >
                  {t.clearCompare}
                </button>
              )}
            </div>
            {view === "explore" && (
              <div className="results-toolbar">
                <div className="result-count">
                  <strong>{loading ? "—" : number(count, language)}</strong>{" "}
                  {t.results}
                </div>
                <button
                  className="secondary-button mobile-filter"
                  onClick={() => setFilterOpen(true)}
                >
                  <SlidersHorizontal size={17} />
                  {t.filters}
                </button>
                <label className="sort-select">
                  <span>{t.sort}</span>
                  <select
                    value={filters.ordering}
                    onChange={(event) =>
                      changeFilter("ordering", event.target.value)
                    }
                  >
                    <option value="newest">{t.newest}</option>
                    <option value="relevance">{t.relevance}</option>
                    <option value="salary">{t.salarySort}</option>
                  </select>
                  <ChevronDown size={15} />
                </label>
              </div>
            )}
            {view === "explore" && activeFilters.length > 0 && (
              <div className="active-filters">
                {activeFilters.map(([key, value]) => (
                  <button
                    key={key}
                    onClick={() => {
                      changeFilter(key as keyof Filters, "");
                      if (key === "q") setDraft("");
                    }}
                  >
                    <span>
                      {choice(key, t)}:{" "}
                      {key === "company"
                        ? facets?.companies.find(
                            (c) => String(c.value) === value,
                          )?.label
                        : key === "salary_min" || key === "salary_max"
                          ? `${number(Number(value) / 1e6, language)} ${t.million}`
                          : key === "days"
                            ? choice(`day${value}`, t)
                            : key === "source"
                              ? facets?.sources.find(
                                  (source) => source.value === value,
                                )?.label || value
                              : choice(value, t)}
                    </span>
                    <X size={14} />
                  </button>
                ))}
              </div>
            )}
            {loading ? (
              <div
                className="loading-grid"
                role="status"
                aria-label={t.loading}
              >
                {[0, 1, 2].map((n) => (
                  <div key={n} className="skeleton">
                    <div />
                    <div />
                    <div />
                  </div>
                ))}
              </div>
            ) : failed ? (
              <div className="empty-state">
                <Search size={40} />
                <h2>{t.error}</h2>
                <button
                  className="primary-button"
                  onClick={() => setRefresh((n) => n + 1)}
                >
                  {t.retry}
                </button>
              </div>
            ) : view === "compare" ? (
              <Comparison
                jobs={jobs}
                language={language}
                onRemove={toggleCompare}
                onOpen={showJob}
                onExplore={() => setView("explore")}
              />
            ) : jobs.length === 0 ? (
              <div className="empty-state">
                <BriefcaseBusiness size={42} />
                <h2>{view === "saved" ? t.savedEmpty : t.empty}</h2>
                <p>{view === "saved" ? t.savedEmptyDesc : t.emptyDesc}</p>
                <button
                  className="primary-button"
                  onClick={view === "saved" ? () => setView("explore") : reset}
                >
                  {view === "saved" ? t.explore : t.clear}
                </button>
              </div>
            ) : (
              <div className="jobs-grid">
                {jobs.map((job) => (
                  <JobCard
                    key={job.id}
                    job={job}
                    language={language}
                    saved={savedIds.includes(job.id)}
                    compared={compareIds.includes(job.id)}
                    compareFull={compareIds.length >= 3}
                    onSave={() => toggleSave(job.id)}
                    onCompare={() => toggleCompare(job.id)}
                    onOpen={() => showJob(job)}
                  />
                ))}
              </div>
            )}
            {view === "explore" &&
              !loading &&
              !failed &&
              !!data &&
              data.count > 10 && (
                <div className="pagination">
                  <button
                    className="secondary-button"
                    disabled={!data.previous}
                    onClick={() => {
                      setPage((p) => p - 1);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    {language === "fa" ? (
                      <ArrowRight size={17} />
                    ) : (
                      <ArrowLeft size={17} />
                    )}{" "}
                    {t.previous}
                  </button>
                  <span>
                    {t.page} {number(page, language)} /{" "}
                    {number(Math.ceil(data.count / 10), language)}
                  </span>
                  <button
                    className="secondary-button"
                    disabled={!data.next}
                    onClick={() => {
                      setPage((p) => p + 1);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    {t.next}{" "}
                    {language === "fa" ? (
                      <ArrowLeft size={17} />
                    ) : (
                      <ArrowRight size={17} />
                    )}
                  </button>
                </div>
              )}
          </section>
        </div>
      </main>
      <footer>
        <span className="footer-brand">
          <Radar size={18} /> TorobJob
        </span>
        <span>{t.unofficial}</span>
      </footer>
      {compareIds.length > 0 && view !== "compare" && (
        <div className="compare-dock">
          <Scale size={22} />
          <span>
            {number(compareIds.length, language)} / {number(3, language)}{" "}
            {t.compare}
          </span>
          <button className="primary-button" onClick={() => setView("compare")}>
            {t.compare}
          </button>
          <button
            className="icon-button"
            onClick={() => setCompareIds([])}
            aria-label={t.clearCompare}
          >
            <X size={18} />
          </button>
        </div>
      )}
      {openJob && (
        <JobDetails
          key={openJob.id}
          job={openJob}
          company={company}
          language={language}
          saved={savedIds.includes(openJob.id)}
          onClose={() => setOpenJob(null)}
          onSave={() => toggleSave(openJob.id)}
          onCompany={showCompany}
          onCompanyJobs={() => {
            reset();
            changeFilter("company", String(openJob.company.id));
            setView("explore");
            setOpenJob(null);
          }}
        />
      )}
    </div>
  );
}
