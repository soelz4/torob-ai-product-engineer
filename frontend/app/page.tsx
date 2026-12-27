"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { flushSync } from "react-dom";
import {
  ArrowLeft,
  ArrowRight,
  Bookmark,
  Bell,
  BookmarkPlus,
  BriefcaseBusiness,
  ChevronDown,
  CircleDot,
  Globe,
  MapPin,
  Moon,
  Radar,
  Scale,
  Search,
  Sparkles,
  SlidersHorizontal,
  Sun,
  UserRound,
  Target,
  ClipboardList,
  X,
} from "lucide-react";
import JobCard from "@/components/job-card";
import FilterPanel from "@/components/filters";
import JobDetails from "@/components/job-details";
import Comparison from "@/components/comparison";
import AuthDialog, { type AuthMode } from "@/components/auth-dialog";
import { api, getSession } from "@/lib/api";
import { aiDictionary } from "@/lib/ai-i18n";
import type { AIStatus, Feature } from "@/lib/ai";
import { alertDictionary } from "@/lib/alert-i18n";
import { careerDictionary } from "@/lib/career-i18n";
import type { AccountSession, Application } from "@/lib/career-types";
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
const ProfilePanel = dynamic(() => import("@/components/profile-panel"), {
  loading: () => (
    <div className="skeleton career-loading" aria-busy="true">
      <div />
      <div />
      <div />
    </div>
  ),
});
const ApplicationTracker = dynamic(
  () => import("@/components/application-tracker"),
  {
    loading: () => (
      <div className="skeleton career-loading" aria-busy="true">
        <div />
        <div />
        <div />
      </div>
    ),
  },
);
const SavedSearches = dynamic(() => import("@/components/saved-searches"));
const SaveSearchDialog = dynamic(() =>
  import("@/components/saved-searches").then(
    (module) => module.SaveSearchDialog,
  ),
);
const AlertInbox = dynamic(() => import("@/components/alert-inbox"));
const CareerStudio = dynamic(() => import("@/components/career-studio"), {
  loading: () => (
    <div className="skeleton career-loading" role="status">
      <div />
      <div />
      <div />
    </div>
  ),
});
type View =
  | "explore"
  | "saved"
  | "searches"
  | "alerts"
  | "compare"
  | "recommended"
  | "applications"
  | "profile"
  | "studio";
const views: View[] = [
  "explore",
  "saved",
  "searches",
  "alerts",
  "compare",
  "recommended",
  "applications",
  "profile",
  "studio",
];
function viewFromURL(): View {
  const value = new URLSearchParams(window.location.search).get("view");
  return views.includes(value as View) ? (value as View) : "explore";
}

export default function Home() {
  const [storedLanguage, setLanguage] = useStoredValue(
    "torobjob-language",
    "fa",
  );
  const language: Language = storedLanguage === "en" ? "en" : "fa";
  const [theme, setTheme] = useStoredValue("torobjob-theme", "light");
  const [savedRaw, setSavedRaw] = useStoredValue("torobjob-saved", "[]");
  const guestSavedIds = useMemo(() => parseIds(savedRaw), [savedRaw]);
  const [session, setSession] = useState<AccountSession | null>(null);
  const [authMode, setAuthMode] = useState<AuthMode | null>(null);
  const [resetCredentials, setResetCredentials] = useState<{
    uid: string;
    token: string;
  }>();
  const [pendingSearch, setPendingSearch] = useState(false);
  const [saveSearchOpen, setSaveSearchOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [aiStatus, setAIStatus] = useState<AIStatus | null>(null);
  const [modelRanking, setModelRanking] = useState(false);
  const [alertRefresh, setAlertRefresh] = useState(0);
  const [alertApplication, setAlertApplication] = useState<Application | null>(
    null,
  );
  const [pendingJob, setPendingJob] = useState<number | null>(null);
  const [accountError, setAccountError] = useState("");
  const pendingSaves = useRef(new Set<number>());
  const user = session?.user ?? null;
  const accountId = user?.id ?? null;
  const savedIds = user ? session!.saved_ids : guestSavedIds;
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [view, setView] = useState<View>("explore");
  const [studio, setStudio] = useState<{ feature: Feature; jobs: Job[] }>({
    feature: "match",
    jobs: [],
  });
  const mainRef = useRef<HTMLElement>(null);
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
  const c = careerDictionary[language];
  const a = alertDictionary[language];
  const ai = aiDictionary[language];
  const labels = {
    explore: t.explore,
    saved: t.saved,
    searches: a.searches,
    alerts: a.alerts,
    compare: t.compare,
    recommended: c.recommended,
    applications: c.applications,
    profile: c.profile,
    studio: ai.studio,
  };
  const pagedView =
    view === "explore" ||
    (accountId !== null && (view === "saved" || view === "recommended"));
  const selectedIds =
    view === "saved" ? savedIds : view === "compare" ? compareIds : NO_IDS;
  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = language === "fa" ? "rtl" : "ltr";
    document.documentElement.dataset.theme = theme;
  }, [language, theme]);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const animation = mainRef.current?.animate(
      [
        { opacity: 0.65, transform: "translateY(4px)" },
        { opacity: 1, transform: "translateY(0)" },
      ],
      { duration: 180, easing: "cubic-bezier(.2,.8,.2,1)" },
    );
    return () => animation?.cancel();
  }, [view]);
  const visualChange = (update: () => void) => {
    if (
      document.startViewTransition &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      const transition = document.startViewTransition(() => flushSync(update));
      void transition.finished.catch(() => undefined);
    } else update();
  };
  useEffect(() => {
    const controller = new AbortController();
    getSession(controller.signal)
      .then((result) => {
        setSession(result);
        setView(viewFromURL());
        const params = new URLSearchParams(window.location.search);
        const uid = params.get("reset_uid");
        const token = params.get("reset_token");
        if (uid && token) {
          setResetCredentials({ uid, token });
          setAuthMode("reset");
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) setAccountError(error.message);
      });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    const goBack = () => {
      setView(viewFromURL());
      setPage(1);
      setOpenJob(null);
      setAlertApplication(null);
      setFilterOpen(false);
      setLoading(true);
      setFailed(false);
    };
    window.addEventListener("popstate", goBack);
    return () => window.removeEventListener("popstate", goBack);
  }, []);
  useEffect(() => {
    if (view !== "recommended" || accountId === null) return;
    const controller = new AbortController();
    api<AIStatus>("/api/ai/status/", "GET", undefined, controller.signal)
      .then(setAIStatus)
      .catch(() => undefined);
    return () => controller.abort();
  }, [view, accountId]);
  useEffect(() => {
    const controller = new AbortController();
    getJSON<Facets>("/api/jobs/facets/", controller.signal)
      .then(setFacets)
      .catch(() => undefined);
    return () => controller.abort();
  }, [refresh]);
  useEffect(() => {
    if (
      view === "profile" ||
      view === "studio" ||
      view === "applications" ||
      view === "searches" ||
      view === "alerts" ||
      (view === "recommended" && accountId === null)
    )
      return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setFailed(false);
      try {
        if (
          view === "explore" ||
          ((view === "saved" || view === "recommended") && accountId !== null)
        ) {
          const params = new URLSearchParams({
            page: String(page),
            page_size: "10",
          });
          if (view === "recommended") params.set("smart", "true");
          if (view === "explore") {
            for (const [key, value] of Object.entries(filters))
              if (value) params.set(key, value);
          }
          const endpoint =
            view === "explore"
              ? "/api/jobs/"
              : view === "saved"
                ? "/api/career/saved/"
                : "/api/career/recommendations/";
          const result =
            view === "recommended" && modelRanking
              ? await api<JobPage>(
                  `${endpoint}?${params}`,
                  "POST",
                  { use_provider: true },
                  controller.signal,
                )
              : await getJSON<JobPage>(
                  `${endpoint}?${params}`,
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
  }, [filters, page, refresh, view, selectedIds, accountId, modelRanking]);
  useEffect(() => {
    if (accountId === null) return;
    const controller = new AbortController();
    const update = () => {
      if (document.visibilityState !== "visible") return;
      api<{ count: number }>(
        "/api/career/alerts/unread-count/",
        "GET",
        undefined,
        controller.signal,
      )
        .then((result) => {
          if (!controller.signal.aborted) setUnreadCount(result.count);
        })
        .catch(() => undefined);
    };
    update();
    const timer = setInterval(update, 60_000);
    document.addEventListener("visibilitychange", update);
    return () => {
      controller.abort();
      clearInterval(timer);
      document.removeEventListener("visibilitychange", update);
    };
  }, [accountId, alertRefresh, view]);
  const navigate = (next: View) => {
    setAlertApplication(null);
    if (next === view && page === 1) setRefresh((n) => n + 1);
    if (next !== view) {
      const url = new URL(window.location.href);
      if (next === "explore") url.searchParams.delete("view");
      else url.searchParams.set("view", next);
      window.history.pushState(null, "", url);
      window.scrollTo(0, 0);
    }
    setPage(1);
    setView(next);
    setLoading(true);
    setFailed(false);
    setAccountError("");
    setFilterOpen(false);
  };
  const changeFilter = (key: keyof Filters, value: string) => {
    setFilters((previous) => ({ ...previous, [key]: value }));
    setPage(1);
  };
  const reset = () => {
    setFilters(emptyFilters);
    setDraft("");
    setPage(1);
  };
  const toggleSave = async (id: number) => {
    const exists = savedIds.includes(id);
    if (!user) {
      setSavedRaw(
        JSON.stringify(
          exists ? savedIds.filter((value) => value !== id) : [...savedIds, id],
        ),
      );
      return;
    }
    if (pendingSaves.current.has(id)) return;
    pendingSaves.current.add(id);
    try {
      await api(`/api/career/saved/${id}/`, exists ? "DELETE" : "PUT");
      setSession((current) =>
        current?.user?.id === user.id
          ? {
              ...current,
              saved_ids: exists
                ? current.saved_ids.filter((value) => value !== id)
                : [...new Set([...current.saved_ids, id])],
            }
          : current,
      );
      if (view === "saved") setPage(1);
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : c.error);
    } finally {
      pendingSaves.current.delete(id);
    }
  };
  const acceptSession = (next: AccountSession) => {
    setSession(next);
    if (!next.user) {
      setUnreadCount(0);
      setModelRanking(false);
      setAIStatus(null);
      setSaveSearchOpen(false);
      setCompareIds([]);
      navigate("explore");
    }
  };
  const authenticateUser = async (next: AccountSession) => {
    let updated = next;
    if (next.user && guestSavedIds.length) {
      try {
        const result = await api<{ saved_ids: number[] }>(
          "/api/career/saved/import/",
          "POST",
          { ids: guestSavedIds },
        );
        updated = { ...next, saved_ids: result.saved_ids };
        setSavedRaw("[]");
      } catch (error) {
        setAccountError(error instanceof Error ? error.message : c.error);
      }
    }
    setSession(updated);
    if (pendingJob !== null) {
      try {
        await api("/api/career/applications/", "POST", { job_id: pendingJob });
        navigate("applications");
      } catch (error) {
        setAccountError(error instanceof Error ? error.message : c.error);
      }
      setPendingJob(null);
    } else if (pendingSearch) {
      setSaveSearchOpen(true);
    } else if (view === "explore") navigate("profile");
  };
  const signOut = async () => {
    try {
      acceptSession(await api<AccountSession>("/api/account/logout/", "POST"));
    } catch (error) {
      setAccountError(error instanceof Error ? error.message : c.error);
    }
  };
  const trackJob = async (job: Job) => {
    if (!user) {
      setPendingJob(job.id);
      setOpenJob(null);
      setAuthMode("login");
      return;
    }
    try {
      await api("/api/career/applications/", "POST", { job_id: job.id });
      setOpenJob(null);
      navigate("applications");
    } catch (error) {
      setOpenJob(null);
      setAccountError(error instanceof Error ? error.message : c.error);
    }
  };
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
  const openStudio = (feature: Feature, jobs: Job[] = []) => {
    setStudio({ feature, jobs });
    setOpenJob(null);
    navigate("studio");
  };
  const openJobById = async (id: number) => {
    try {
      showJob(await getJSON<Job>(`/api/jobs/${id}/`));
    } catch {
      setOpenJob(null);
      setAccountError(ai.error);
    }
  };
  const activeFilters = Object.entries(filters).filter(
    ([key, value]) =>
      value && key !== "ordering" && !(key === "mode" && value === "keyword"),
  );
  const jobs = pagedView ? data?.results || [] : selectedData;
  const count = pagedView ? data?.count || 0 : selectedData.length;
  const selectedNav = (key: View) =>
    view === key ||
    (key === "saved" && view === "searches") ||
    (key === "recommended" && view === "studio");
  const savedTabs = (
    <div className="section-tabs" role="group" aria-label={t.saved}>
      <button
        className={view === "saved" ? "active" : ""}
        aria-pressed={view === "saved"}
        onClick={() => navigate("saved")}
      >
        {t.saved}
      </button>
      <button
        className={view === "searches" ? "active" : ""}
        aria-pressed={view === "searches"}
        onClick={() => navigate("searches")}
      >
        {a.searches}
      </button>
    </div>
  );
  const nav = (key: typeof view, Icon: typeof Search, badge?: number) => (
    <button
      className={`nav-link ${selectedNav(key) ? "active" : ""}`}
      onClick={() => navigate(key)}
      aria-current={selectedNav(key) ? "page" : undefined}
      aria-label={labels[key]}
    >
      <Icon size={18} />
      <span>{labels[key]}</span>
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
              navigate("explore");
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
          <nav
            className="desktop-nav"
            aria-label={language === "fa" ? "ناوبری اصلی" : "Main navigation"}
          >
            {nav("explore", Search)}
            {nav("recommended", Target)}
            {nav("saved", Bookmark, savedIds.length)}
            {nav("applications", ClipboardList)}
            {nav("compare", Scale, compareIds.length)}
          </nav>
          <div className="header-controls">
            <button
              className="language-button"
              aria-label={t.language}
              title={t.language}
              onClick={() =>
                visualChange(() => {
                  const next = language === "fa" ? "en" : "fa";
                  document.documentElement.lang = next;
                  document.documentElement.dir = next === "fa" ? "rtl" : "ltr";
                  setLanguage(next);
                })
              }
            >
              <Globe size={18} />
              <span className="language-label">{t.language}</span>
              <span className="language-short" aria-hidden="true">
                {language === "fa" ? "EN" : "فا"}
              </span>
            </button>
            <button
              className="icon-button theme-button"
              aria-label={t.theme}
              title={t.theme}
              onClick={() =>
                visualChange(() => {
                  const next = theme === "dark" ? "light" : "dark";
                  document.documentElement.dataset.theme = next;
                  setTheme(next);
                })
              }
            >
              {theme === "dark" ? <Sun size={20} /> : <Moon size={20} />}
            </button>
            {user && (
              <button
                className={`icon-button notification-button ${view === "alerts" ? "active" : ""}`}
                aria-label={`${a.alerts}${unreadCount ? ` (${number(unreadCount, language)})` : ""}`}
                title={a.alerts}
                aria-current={view === "alerts" ? "page" : undefined}
                onClick={() => navigate("alerts")}
              >
                <Bell size={20} />
                {unreadCount > 0 && (
                  <span className="notification-count" aria-hidden="true">
                    {unreadCount > 99 ? "99+" : number(unreadCount, language)}
                  </span>
                )}
              </button>
            )}
            <button
              className="account-button"
              aria-label={user ? c.profile : c.signIn}
              onClick={() =>
                user ? navigate("profile") : setAuthMode("login")
              }
            >
              <UserRound size={19} />
              <span>{user ? c.profile : c.signIn}</span>
            </button>
          </div>
        </div>
      </header>
      <main ref={mainRef} className="main-container">
        {accountError && (
          <p className="form-error account-error" role="alert">
            {accountError}
            <button className="text-button" onClick={() => setAccountError("")}>
              {t.close}
            </button>
          </p>
        )}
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
        {view === "profile" && user ? (
          <section className="career-workspace">
            <div className="results-heading">
              <div>
                <h1>{c.profile}</h1>
                <p>{c.profileDesc}</p>
              </div>
              <button
                className="secondary-button"
                onClick={() => openStudio("roadmap")}
              >
                <Sparkles size={18} />
                {ai.studioAction}
              </button>
            </div>
            <ProfilePanel
              key={user.id}
              user={user}
              language={language}
              facets={facets}
              onNameChange={(name) =>
                setSession((current) =>
                  current?.user
                    ? { ...current, user: { ...current.user, full_name: name } }
                    : current,
                )
              }
              onSession={acceptSession}
              onSignOut={signOut}
              onRecommendations={() => navigate("recommended")}
            />
          </section>
        ) : view === "studio" && user ? (
          <section className="career-workspace">
            <div className="results-heading">
              <div>
                <h1>{ai.studio}</h1>
                <p>{ai.studioDesc}</p>
              </div>
              <button
                className="secondary-button"
                onClick={() => navigate("recommended")}
              >
                <Target size={18} />
                {c.recommended}
              </button>
            </div>
            <CareerStudio
              key={`${user.id}-${studio.feature}-${studio.jobs.map((job) => job.id).join("-")}`}
              language={language}
              initialFeature={studio.feature}
              initialJobs={studio.jobs}
              onOpenJob={openJobById}
            />
          </section>
        ) : view === "applications" && user ? (
          <section className="career-workspace">
            <div className="results-heading">
              <div>
                <h1>{c.applications}</h1>
                <p>{c.applicationsDesc}</p>
              </div>
            </div>
            <ApplicationTracker
              key={`${user.id}-${alertApplication?.id ?? "list"}`}
              language={language}
              initialApplication={alertApplication}
            />
          </section>
        ) : view === "searches" && user ? (
          <section className="career-workspace">
            {savedTabs}
            <div className="results-heading">
              <div>
                <h1>{a.searches}</h1>
                <p>{a.searchesDesc}</p>
              </div>
              <button
                className="secondary-button"
                onClick={() => navigate("explore")}
              >
                <Search size={17} />
                {t.explore}
              </button>
            </div>
            <SavedSearches
              key={user.id}
              language={language}
              facets={facets}
              onExplore={() => navigate("explore")}
              onOpen={(criteria) => {
                setFilters({ ...emptyFilters, ...criteria });
                setDraft(criteria.q || "");
                navigate("explore");
              }}
            />
          </section>
        ) : view === "alerts" && user ? (
          <section className="career-workspace">
            <div className="results-heading">
              <div>
                <h1>{a.alerts}</h1>
                <p>{a.alertsDesc}</p>
              </div>
            </div>
            <AlertInbox
              key={user.id}
              language={language}
              onJob={showJob}
              onApplication={(application) => {
                navigate("applications");
                setAlertApplication(application);
              }}
              onRead={() => setAlertRefresh((n) => n + 1)}
            />
          </section>
        ) : (view === "recommended" ||
            view === "applications" ||
            view === "searches" ||
            view === "alerts" ||
            view === "profile" ||
            view === "studio") &&
          !user ? (
          <section className="career-workspace">
            {view === "searches" && savedTabs}
            <div className="empty-state">
              <UserRound size={44} />
              <h2>{c.loginPrompt}</h2>
              <p>{c.loginPromptDesc}</p>
              <button
                className="primary-button"
                onClick={() => setAuthMode("login")}
              >
                {c.signIn}
              </button>
              <button
                className="secondary-button"
                onClick={() => setAuthMode("register")}
              >
                {c.signUp}
              </button>
            </div>
          </section>
        ) : (
          <div
            className={`workspace ${view !== "explore" ? "no-sidebar" : ""}`}
          >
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
              {view === "saved" && savedTabs}
              <div className="results-heading">
                <div>
                  <h1>{view === "explore" ? t.resultTitle : labels[view]}</h1>
                  <p>
                    {view === "explore"
                      ? t.resultDesc
                      : view === "saved"
                        ? t.savedDesc
                        : view === "recommended"
                          ? c.recommendedDesc
                          : t.compareDesc}
                  </p>
                </div>
                {view === "explore" && (
                  <button
                    className="secondary-button save-search-button"
                    onClick={() => {
                      if (user) setSaveSearchOpen(true);
                      else {
                        setPendingSearch(true);
                        setAuthMode("login");
                      }
                    }}
                  >
                    <BookmarkPlus size={18} />
                    {a.saveSearch}
                  </button>
                )}
                {view === "compare" && compareIds.length > 0 && (
                  <button
                    className="text-button"
                    onClick={() => setCompareIds([])}
                  >
                    {t.clearCompare}
                  </button>
                )}
                {view === "recommended" && (
                  <div className="ai-heading-actions">
                    <button
                      className="secondary-button"
                      onClick={() => navigate("profile")}
                    >
                      {c.editProfile}
                    </button>
                    <button
                      className="primary-button"
                      onClick={() => openStudio("roadmap")}
                    >
                      <Sparkles size={18} />
                      {ai.studioAction}
                    </button>
                  </div>
                )}
              </div>
              {view === "recommended" && (
                <div className="ai-ranking-note">
                  <Sparkles size={18} />
                  <div>
                    <strong>{ai.ranking}</strong>
                    <p>{ai.rankingDesc}</p>
                    {aiStatus?.private_ranking_allowed && (
                      <label className="ranking-consent">
                        <input
                          type="checkbox"
                          checked={modelRanking}
                          onChange={(event) => {
                            setModelRanking(event.target.checked);
                            setPage(1);
                          }}
                        />
                        {ai.rankingConsent}
                      </label>
                    )}
                  </div>
                </div>
              )}
              {view === "explore" && (
                <div className="search-mode-panel">
                  <div className="search-mode-control">
                    <span>{ai.mode}</span>
                    <div
                      className="search-modes"
                      role="group"
                      aria-label={ai.mode}
                    >
                      {(["keyword", "semantic", "hybrid"] as const).map(
                        (mode) => (
                          <button
                            key={mode}
                            className={
                              (filters.mode || "keyword") === mode
                                ? "active"
                                : ""
                            }
                            aria-pressed={(filters.mode || "keyword") === mode}
                            onClick={() => {
                              setFilters((previous) => ({
                                ...previous,
                                mode,
                                ordering:
                                  mode === "keyword"
                                    ? previous.ordering
                                    : "relevance",
                              }));
                              setPage(1);
                            }}
                          >
                            {mode !== "keyword" && <Sparkles size={14} />}{" "}
                            {ai[mode]}
                          </button>
                        ),
                      )}
                    </div>
                  </div>
                  {filters.mode !== "keyword" && filters.mode && (
                    <p className="muted">{ai.searchHint}</p>
                  )}
                </div>
              )}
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
                        changeFilter(
                          key as keyof Filters,
                          key === "mode" ? "keyword" : "",
                        );
                        if (key === "q") setDraft("");
                      }}
                    >
                      <span>
                        {choice(key, t)}:{" "}
                        {key === "mode"
                          ? ai[value as "keyword" | "hybrid" | "semantic"]
                          : key === "company"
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
                  onExplore={() => navigate("explore")}
                  onAnalyze={() => openStudio("comparison", jobs)}
                />
              ) : jobs.length === 0 ? (
                <div className="empty-state">
                  <BriefcaseBusiness size={42} />
                  <h2>
                    {view === "saved"
                      ? t.savedEmpty
                      : view === "recommended"
                        ? c.noMatches
                        : t.empty}
                  </h2>
                  <p>
                    {view === "saved"
                      ? t.savedEmptyDesc
                      : view === "recommended"
                        ? c.profileRequiredDesc
                        : t.emptyDesc}
                  </p>
                  <button
                    className="primary-button"
                    onClick={
                      view === "saved"
                        ? () => navigate("explore")
                        : view === "recommended"
                          ? () => navigate("profile")
                          : reset
                    }
                  >
                    {view === "saved"
                      ? t.explore
                      : view === "recommended"
                        ? c.editProfile
                        : t.clear}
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
              {pagedView &&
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
        )}
      </main>
      <footer>
        <span className="footer-brand">
          <Radar size={18} /> TorobJob
        </span>
        <span>{t.unofficial}</span>
      </footer>
      <nav
        className="mobile-nav"
        aria-label={language === "fa" ? "ناوبری موبایل" : "Mobile navigation"}
      >
        {nav("explore", Search)}
        {nav("recommended", Target)}
        {nav("saved", Bookmark, savedIds.length)}
        {nav("applications", ClipboardList)}
        {nav("profile", UserRound)}
      </nav>
      {compareIds.length > 0 && view !== "compare" && (
        <div className="compare-dock">
          <Scale size={22} />
          <span>
            {number(compareIds.length, language)} / {number(3, language)}{" "}
            {t.compare}
          </span>
          <button
            className="primary-button"
            onClick={() => navigate("compare")}
          >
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
          onTrack={() => trackJob(openJob)}
          onAnalyze={() => openStudio("match", [openJob])}
          onOpenJob={openJobById}
          onCompanyJobs={() => {
            reset();
            changeFilter("company", String(openJob.company.id));
            navigate("explore");
            setOpenJob(null);
          }}
        />
      )}
      {saveSearchOpen && user && (
        <SaveSearchDialog
          filters={filters}
          language={language}
          facets={facets}
          onClose={() => setSaveSearchOpen(false)}
          onSaved={() => navigate("searches")}
        />
      )}
      {authMode && (
        <AuthDialog
          initialMode={authMode}
          language={language}
          resetEnabled={session?.password_reset_enabled ?? false}
          resetCredentials={resetCredentials}
          onComplete={authenticateUser}
          onClose={() => {
            setAuthMode(null);
            setPendingJob(null);
            setPendingSearch(false);
          }}
        />
      )}
    </div>
  );
}
