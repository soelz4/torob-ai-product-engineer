"use client";

import { useEffect, useState } from "react";
import {
  BookOpen,
  ClipboardCheck,
  FilePenLine,
  Route,
  Scale,
  Search,
  ShieldCheck,
  Sparkles,
  Target,
  Trash2,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  features,
  type AIStatus,
  type AnalysisResult,
  type AnalysisRun,
  type Feature,
} from "@/lib/ai";
import { aiDictionary } from "@/lib/ai-i18n";
import type { Page, Resume } from "@/lib/career-types";
import { dictionary, number } from "@/lib/i18n";
import type { Job, JobPage, Language } from "@/lib/types";

const icons = {
  match: Target,
  gap: ClipboardCheck,
  optimize: FilePenLine,
  interview: BookOpen,
  roadmap: Route,
  comparison: Scale,
};
const required = new Set<Feature>(["match", "gap", "interview", "comparison"]);

export default function CareerStudio({
  language,
  initialFeature,
  initialJobs,
  onOpenJob,
}: {
  language: Language;
  initialFeature: Feature;
  initialJobs: Job[];
  onOpenJob: (id: number) => void;
}) {
  const t = aiDictionary[language];
  const common = dictionary[language];
  const [feature, setFeature] = useState(initialFeature);
  const [selected, setSelected] = useState<Job[]>(initialJobs);
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<Job[]>([]);
  const [pickerOpen, setPickerOpen] = useState(
    initialJobs.length === 0 && required.has(initialFeature),
  );
  const [searchLoading, setSearchLoading] = useState(false);
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [resume, setResume] = useState("");
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [consent, setConsent] = useState(false);
  const [run, setRun] = useState<AnalysisRun | null>(null);
  const [history, setHistory] = useState<AnalysisRun[]>([]);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const busy =
    submitting || run?.status === "pending" || run?.status === "running";
  const max = feature === "comparison" ? 3 : 1;
  const minimum = feature === "comparison" ? 2 : required.has(feature) ? 1 : 0;

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api<Resume[]>(
        "/api/career/resumes/",
        "GET",
        undefined,
        controller.signal,
      ),
      api<AIStatus>("/api/ai/status/", "GET", undefined, controller.signal),
    ])
      .then(([files, state]) => {
        setResumes(files);
        setStatus(state);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(t.error);
      });
    return () => controller.abort();
  }, [t.error]);
  useEffect(() => {
    const controller = new AbortController();
    api<Page<AnalysisRun>>(
      "/api/ai/analyses/?page_size=8",
      "GET",
      undefined,
      controller.signal,
    )
      .then((data) => setHistory(data.results))
      .catch(() => undefined);
    return () => controller.abort();
  }, [refresh]);
  useEffect(() => {
    if (!pickerOpen) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setSearchLoading(true);
      const params = new URLSearchParams({
        q: query.trim(),
        page_size: "8",
        ordering: query.trim() ? "relevance" : "newest",
        mode: "keyword",
      });
      api<JobPage>(`/api/jobs/?${params}`, "GET", undefined, controller.signal)
        .then((response) => setMatches(response.results))
        .catch(() => {
          if (!controller.signal.aborted) setError(t.error);
        })
        .finally(() => {
          if (!controller.signal.aborted) setSearchLoading(false);
        });
    }, 280);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, pickerOpen, t.error]);
  const runId = run?.id;
  const runStatus = run?.status;
  useEffect(() => {
    if (!runId || (runStatus !== "running" && runStatus !== "pending")) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let failures = 0;
    const poll = async () => {
      try {
        const result = await api<AnalysisRun>(
          `/api/ai/analyses/${runId}/`,
          "GET",
          undefined,
          controller.signal,
        );
        if (controller.signal.aborted) return;
        failures = 0;
        setRun(result);
        if (result.status === "running" || result.status === "pending")
          timer = setTimeout(poll, 1800);
        else setRefresh((n) => n + 1);
      } catch {
        if (controller.signal.aborted) return;
        if (++failures < 3) timer = setTimeout(poll, 3000);
        else {
          setError(t.error);
          setRun(null);
        }
      }
    };
    timer = setTimeout(poll, 1000);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [runId, runStatus, t.error]);
  function chooseFeature(next: Feature) {
    setFeature(next);
    setRun(null);
    setError("");
    if (next !== "comparison") setSelected((jobs) => jobs.slice(0, 1));
    setPickerOpen(
      required.has(next) && selected.length < (next === "comparison" ? 2 : 1),
    );
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const result = await api<AnalysisRun>("/api/ai/analyses/", "POST", {
        feature,
        language,
        job_ids: selected.map((job) => job.id),
        resume_id: resume || null,
        use_provider: consent && !!status?.private_provider_allowed,
      });
      setRun(result);
      setRefresh((n) => n + 1);
      setPickerOpen(false);
    } catch (error) {
      setError(error instanceof Error ? error.message : t.error);
    } finally {
      setSubmitting(false);
    }
  }
  async function remove(id: string) {
    if (!window.confirm(t.removeConfirm)) return;
    try {
      await api(`/api/ai/analyses/${id}/`, "DELETE");
      if (run?.id === id) setRun(null);
      setHistory((previous) => previous.filter((entry) => entry.id !== id));
    } catch (error) {
      setError(error instanceof Error ? error.message : t.error);
    }
  }
  const result =
    run?.status === "complete" ? (run.result as AnalysisResult) : null;
  const descriptions = {
    match: t.matchDesc,
    gap: t.gapDesc,
    optimize: t.optimizeDesc,
    interview: t.interviewDesc,
    roadmap: t.roadmapDesc,
    comparison: t.comparisonDesc,
  };
  return (
    <div className="ai-studio">
      <div className="ai-status-bar">
        <span className="ai-mode">
          <Sparkles size={16} />
          {status?.chat_configured || status?.embeddings_configured
            ? t.providerReady
            : t.local}
        </span>
        <span className="muted">
          {status && !status.chat_configured && !status.embeddings_configured
            ? t.providerMissing
            : t.useProfile}
        </span>
      </div>
      <div className="studio-grid">
        <section className="career-panel studio-form">
          <div
            className="studio-features"
            role="group"
            aria-label={t.studioAction}
          >
            {features.map((key) => {
              const Icon = icons[key];
              return (
                <button
                  key={key}
                  className={`studio-feature ${key === feature ? "active" : ""}`}
                  aria-pressed={key === feature}
                  disabled={busy}
                  onClick={() => chooseFeature(key)}
                >
                  <Icon size={20} />
                  <span>{t[key]}</span>
                </button>
              );
            })}
          </div>
          <p className="muted">{descriptions[feature]}</p>
          <form className="career-form" onSubmit={submit}>
            <div className="studio-selection">
              <div className="search-card-heading">
                <strong>
                  {feature === "comparison"
                    ? t.selectMultiple
                    : required.has(feature)
                      ? t.selectJobs
                      : t.optionalJob}
                </strong>
                <button
                  className="text-button"
                  type="button"
                  disabled={busy}
                  onClick={() => setPickerOpen(!pickerOpen)}
                >
                  <Search size={16} />
                  {t.selectJobs}
                </button>
              </div>
              {selected.length > 0 && (
                <div className="selected-jobs">
                  {selected.map((job) => (
                    <div key={job.id}>
                      <span dir="auto">
                        {job.title} · {job.company.name}
                      </span>
                      <button
                        className="icon-button"
                        type="button"
                        disabled={busy}
                        aria-label={`${common.close} ${job.title}`}
                        onClick={() =>
                          setSelected((previous) =>
                            previous.filter((record) => record.id !== job.id),
                          )
                        }
                      >
                        <X size={15} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              {pickerOpen && (
                <div className="studio-job-picker">
                  <label>
                    {t.searchJobs}
                    <input
                      value={query}
                      onChange={(event) => setQuery(event.target.value)}
                      maxLength={255}
                      aria-label={t.searchJobs}
                    />
                  </label>
                  <div className="studio-job-results" aria-busy={searchLoading}>
                    {searchLoading && (
                      <p className="muted" role="status">
                        {common.loading}
                      </p>
                    )}
                    {!searchLoading && matches.length === 0 && (
                      <p className="muted">{common.empty}</p>
                    )}
                    {matches.map((job) => (
                      <button
                        type="button"
                        key={job.id}
                        disabled={
                          busy ||
                          selected.some((record) => record.id === job.id) ||
                          selected.length >= max
                        }
                        onClick={() => {
                          setSelected((previous) => [...previous, job]);
                          if (max === 1) setPickerOpen(false);
                        }}
                      >
                        <strong dir="auto">{job.title}</strong>
                        <small dir="auto">
                          {job.company.name} · {job.location}
                        </small>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
            <label>
              {t.resume}
              <select
                aria-label={t.resume}
                value={resume}
                disabled={busy}
                onChange={(event) => setResume(event.target.value)}
              >
                <option value="">{t.profileOnly}</option>
                {resumes.map((file) => (
                  <option key={file.id} value={file.id}>
                    {file.label}
                  </option>
                ))}
              </select>
            </label>
            <p className="ai-privacy">
              <ShieldCheck size={18} />
              {t.privacy}
            </p>
            {status?.private_provider_allowed && (
              <label className="alert-checkbox">
                <input
                  type="checkbox"
                  checked={consent}
                  disabled={busy}
                  onChange={(event) => setConsent(event.target.checked)}
                />
                {t.consent}
              </label>
            )}
            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}
            <button
              type="submit"
              className="primary-button"
              disabled={
                busy || selected.length < minimum || selected.length > max
              }
            >
              <Sparkles size={18} />
              {busy ? t.running : t.run}
            </button>
          </form>
        </section>
        <section className="career-panel studio-result" aria-live="polite">
          {busy ? (
            <div className="ai-progress">
              <span className="ai-progress-icon">
                <Sparkles size={28} />
              </span>
              <h2>{t.running}</h2>
              <p className="muted">
                {run?.status === "pending" ? t.pending : descriptions[feature]}
              </p>
              <div className="skeleton">
                <div />
                <div />
                <div />
              </div>
            </div>
          ) : run?.status === "failed" ? (
            <div className="empty-state">
              <Sparkles size={36} />
              <h2>{t.failed}</h2>
            </div>
          ) : result ? (
            <div className="ai-analysis-result entrance">
              <div className="search-card-heading">
                <h2>{t[run!.feature]}</h2>
                <span className="ai-mode">
                  <Sparkles size={14} />
                  {result.mode === "model" ? t.model : t.local}
                </span>
              </div>
              {run!.language !== language && (
                <p className="muted">{t.resultLanguage}</p>
              )}
              {result.resume_state === "unreadable" && (
                <p className="muted" role="status">
                  {t.unreadable}
                </p>
              )}
              {result.score !== null && (
                <div className="ai-coverage">
                  <strong>{number(result.score, language)}%</strong>
                  <div>
                    <h3>
                      {t.coverage} · {number(result.matched || 0, language)}/
                      {number(result.total || 0, language)}
                    </h3>
                    <div
                      className="ai-meter"
                      role="progressbar"
                      aria-label={t.coverage}
                      aria-valuenow={result.score}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <span style={{ width: `${result.score}%` }} />
                    </div>
                    <p className="muted">{t.coverageDesc}</p>
                  </div>
                </div>
              )}
              {!!result.relevance?.length && (
                <section className="ai-result-section">
                  <h3>{t.relevance}</h3>
                  <p className="muted">{t.relevanceDesc}</p>
                  {result.relevance.map((entry) => (
                    <div key={entry.job_id} className="ai-relevance-row">
                      <span dir="auto">{entry.title}</span>
                      <strong>{number(entry.score, language)}%</strong>
                      <small>
                        {entry.mode === "model" ? t.model : t.rankingLocal}
                      </small>
                    </div>
                  ))}
                </section>
              )}
              {result.sections.map((group, i) => (
                <section key={i} className="ai-result-section">
                  <h3 dir="auto">{group.title}</h3>
                  {group.items.length === 0 ? (
                    <p className="muted">{t.noResults}</p>
                  ) : (
                    group.items.map((entry, j) => (
                      <article key={j} className="ai-result-item">
                        <strong dir="auto">{entry.title}</strong>
                        <p dir="auto">{entry.detail}</p>
                        {entry.evidence.length > 0 && (
                          <details>
                            <summary>{t.evidence}</summary>
                            <ul className="ai-evidence-list">
                              {entry.evidence.map((text, k) => (
                                <li dir="auto" key={k}>
                                  {text}
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}
                        {entry.job_id && (
                          <button
                            className="text-button"
                            onClick={() => onOpenJob(entry.job_id!)}
                          >
                            {t.showDetails}
                          </button>
                        )}
                      </article>
                    ))
                  )}
                </section>
              ))}
            </div>
          ) : (
            <div className="empty-state studio-placeholder">
              <Sparkles size={44} />
              <h2>{t[feature]}</h2>
              <p>{descriptions[feature]}</p>
              <p className="muted">{t.useProfile}</p>
            </div>
          )}
        </section>
      </div>
      {history.length > 0 && (
        <section className="career-panel ai-history">
          <h2>{t.history}</h2>
          {history.map((entry) => (
            <div key={entry.id} className="ai-history-row">
              <button
                className="text-button"
                disabled={busy}
                onClick={() => setRun(entry)}
              >
                <span>{t[entry.feature]}</span>
                <small>
                  {new Date(entry.created_at).toLocaleDateString(
                    language === "fa" ? "fa-IR" : "en-US",
                  )}{" "}
                  ·{" "}
                  {entry.status === "complete"
                    ? t.complete
                    : entry.status === "failed"
                      ? t.failed
                      : t.pending}
                </small>
              </button>
              <button
                className="icon-button"
                disabled={busy}
                aria-label={t.remove}
                title={t.remove}
                onClick={() => remove(entry.id)}
              >
                <Trash2 size={17} />
              </button>
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
