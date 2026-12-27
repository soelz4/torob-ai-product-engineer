"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  BriefcaseBusiness,
  CalendarDays,
  FileText,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { careerDictionary } from "@/lib/career-i18n";
import {
  applicationStatuses,
  type Application,
  type ApplicationStatus,
  type Page,
  type Resume,
} from "@/lib/career-types";
import { dictionary, number } from "@/lib/i18n";
import type { Language } from "@/lib/types";
import { CompanyMark } from "./job-card";

function ApplicationEditor({
  application,
  resumes,
  language,
  onClose,
  onSaved,
}: {
  application: Application | null;
  resumes: Resume[];
  language: Language;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = careerDictionary[language];
  const common = dictionary[language];
  const dialog = useRef<HTMLDialogElement>(null);
  const [stage, setStage] = useState<ApplicationStatus>(
    application?.status || "interested",
  );
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (key: string) => String(form.get(key) || "");
    const salary = value("offer_salary");
    const payload = {
      title: value("title"),
      company_name: value("company_name"),
      source_url: value("source_url"),
      status: stage,
      resume_id: value("resume_id") || null,
      applied_on: value("applied_on") || null,
      follow_up_on: value("follow_up_on") || null,
      offer_salary: salary ? Math.round(Number(salary) * 1e6) : null,
      offer_deadline: value("offer_deadline") || null,
      notes: value("notes"),
    };
    setBusy(true);
    setError("");
    try {
      await api(
        application
          ? `/api/career/applications/${application.id}/`
          : "/api/career/applications/",
        application ? "PATCH" : "POST",
        payload,
      );
      onSaved();
      onClose();
    } catch (error) {
      setError(error instanceof Error ? error.message : t.error);
    } finally {
      setBusy(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      className="job-dialog"
      aria-labelledby="application-editor-title"
      onCancel={onClose}
    >
      <div className="dialog-inner">
        <button
          className="icon-button dialog-close"
          aria-label={common.close}
          onClick={onClose}
        >
          <X size={20} />
        </button>
        <h2 id="application-editor-title">
          {application ? t.editApplication : t.addApplication}
        </h2>
        <p className="muted">{t.jobLinkNote}</p>
        <form className="career-form" onSubmit={submit}>
          <div className="field-grid">
            <label>
              {t.applicationTitle}
              <input
                name="title"
                defaultValue={application?.title}
                maxLength={255}
                required
              />
            </label>
            <label>
              {t.company_name}
              <input
                name="company_name"
                defaultValue={application?.company_name}
                maxLength={255}
                required
              />
            </label>
            <label className="span-two">
              {t.source_url}
              <input
                type="url"
                name="source_url"
                defaultValue={application?.source_url}
                maxLength={2000}
              />
            </label>
            <label>
              {t.status}
              <select
                aria-label={t.status}
                value={stage}
                onChange={(e) => setStage(e.target.value as ApplicationStatus)}
              >
                {applicationStatuses.map((status) => (
                  <option value={status} key={status}>
                    {t[status]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t.resume_id}
              <select
                name="resume_id"
                defaultValue={application?.resume_id || ""}
              >
                <option value="">{t.noResume}</option>
                {resumes.map((resume) => (
                  <option value={resume.id} key={resume.id}>
                    {resume.label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t.applied_on}
              <input
                type="date"
                name="applied_on"
                defaultValue={application?.applied_on || ""}
              />
            </label>
            <label>
              {t.follow_up_on}
              <input
                type="date"
                name="follow_up_on"
                defaultValue={application?.follow_up_on || ""}
              />
            </label>
            <label>
              {t.offer_salary} ({common.million})
              <input
                type="number"
                min="0"
                max="1000000"
                step="0.1"
                name="offer_salary"
                defaultValue={
                  application?.offer_salary == null
                    ? ""
                    : application.offer_salary / 1e6
                }
              />
            </label>
            <label>
              {t.offer_deadline}
              <input
                type="date"
                name="offer_deadline"
                defaultValue={application?.offer_deadline || ""}
              />
            </label>
            <label className="span-two">
              {t.notes}
              <textarea
                rows={4}
                maxLength={5000}
                name="notes"
                defaultValue={application?.notes}
              />
            </label>
          </div>
          {error && (
            <p role="alert" className="form-error">
              {error}
            </p>
          )}
          <button className="primary-button" disabled={busy} type="submit">
            {busy ? t.saving : t.saveChanges}
          </button>
        </form>
      </div>
    </dialog>
  );
}

export default function ApplicationTracker({
  language,
  initialApplication,
}: {
  language: Language;
  initialApplication?: Application | null;
}) {
  const t = careerDictionary[language];
  const common = dictionary[language];
  const [data, setData] = useState<Page<Application> | null>(null);
  const [stats, setStats] = useState<
    Partial<Record<ApplicationStatus, number>>
  >({});
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [error, setError] = useState("");
  const [editor, setEditor] = useState<{
    application: Application | null;
  } | null>(initialApplication ? { application: initialApplication } : null);
  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams({ page: String(page), page_size: "12" });
    if (filter) query.set("status", filter);
    Promise.all([
      api<Page<Application>>(
        `/api/career/applications/?${query}`,
        "GET",
        undefined,
        controller.signal,
      ),
      api<Partial<Record<ApplicationStatus, number>>>(
        "/api/career/applications/stats/",
        "GET",
        undefined,
        controller.signal,
      ),
      api<Resume[]>(
        "/api/career/resumes/",
        "GET",
        undefined,
        controller.signal,
      ),
    ])
      .then(([data, stats, resumes]) => {
        setData(data);
        setStats(stats);
        setResumes(resumes);
        setError("");
      })
      .catch((error) => {
        if (!controller.signal.aborted) setError(error.message);
      });
    return () => controller.abort();
  }, [filter, page, refresh]);
  async function changeStatus(id: number, status: ApplicationStatus) {
    setError("");
    try {
      await api(`/api/career/applications/${id}/`, "PATCH", { status });
      setRefresh((n) => n + 1);
    } catch (error) {
      setError(error instanceof Error ? error.message : t.error);
    }
  }
  async function remove(id: number) {
    if (!window.confirm(t.removeApplication)) return;
    setError("");
    try {
      await api(`/api/career/applications/${id}/`, "DELETE");
      if (data?.results.length === 1 && page > 1) setPage((p) => p - 1);
      setRefresh((n) => n + 1);
    } catch (error) {
      setError(error instanceof Error ? error.message : t.error);
    }
  }
  const total = Object.values(stats).reduce(
    (sum, value) => sum + (value || 0),
    0,
  );
  return (
    <div className="application-workspace">
      <div className="tracker-stats">
        {(
          ["interested", "applied", "interview", "offer", "accepted"] as const
        ).map((stage) => (
          <button
            key={stage}
            className={`tracker-stat ${filter === stage ? "selected" : ""}`}
            aria-pressed={filter === stage}
            onClick={() => {
              setFilter(filter === stage ? "" : stage);
              setPage(1);
            }}
          >
            <span>{t[stage]}</span>
            <strong>{number(stats[stage] || 0, language)}</strong>
          </button>
        ))}
      </div>
      <div className="tracker-toolbar">
        <div className="result-count">
          <strong>{number(total, language)}</strong> {t.applications}
        </div>
        <label className="tracker-filter">
          <select
            aria-label={t.status}
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">{t.allStages}</option>
            {applicationStatuses.map((stage) => (
              <option value={stage} key={stage}>
                {t[stage]}
              </option>
            ))}
          </select>
        </label>
        <button
          className="primary-button"
          onClick={() => setEditor({ application: null })}
        >
          <Plus size={19} />
          {t.addApplication}
        </button>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {!data ? (
        <div className="empty-state">
          <p>{t.loading}</p>
          {error && (
            <button
              className="secondary-button"
              onClick={() => setRefresh((n) => n + 1)}
            >
              {common.retry}
            </button>
          )}
        </div>
      ) : !data.results.length ? (
        <div className="empty-state">
          <BriefcaseBusiness size={40} />
          <h2>{t.noApplications}</h2>
          <p>{t.noApplicationsDesc}</p>
          <button
            className="primary-button"
            onClick={() => setEditor({ application: null })}
          >
            {t.addApplication}
          </button>
        </div>
      ) : (
        <div className="application-grid">
          {data.results.map((item) => (
            <article className="career-panel application-card" key={item.id}>
              <div className="job-top">
                <CompanyMark name={item.company_name} />
                <div className="job-heading">
                  <h3 dir="auto">{item.title}</h3>
                  <p className="muted" dir="auto">
                    {item.company_name}
                  </p>
                </div>
                <span className={`stage-badge stage-${item.status}`}>
                  {t[item.status]}
                </span>
              </div>
              <label className="status-field">
                {t.status}
                <select
                  aria-label={`${t.status} — ${item.title}`}
                  value={item.status}
                  onChange={(e) =>
                    changeStatus(item.id, e.target.value as ApplicationStatus)
                  }
                >
                  {applicationStatuses.map((stage) => (
                    <option key={stage} value={stage}>
                      {t[stage]}
                    </option>
                  ))}
                </select>
              </label>
              {item.offer_salary !== null && (
                <div className="offer-highlight">
                  <span>{t.offer_salary}</span>
                  <strong>
                    {number(item.offer_salary / 1e6, language)} {common.million}
                  </strong>
                </div>
              )}
              <div className="application-meta">
                {item.applied_on && (
                  <span>
                    <CalendarDays size={15} />
                    {t.applied_on} · {item.applied_on}
                  </span>
                )}
                {item.follow_up_on && (
                  <span>
                    <CalendarDays size={15} />
                    {t.upcoming} · {item.follow_up_on}
                  </span>
                )}
                {item.offer_deadline && (
                  <span>
                    <CalendarDays size={15} />
                    {t.offer_deadline} · {item.offer_deadline}
                  </span>
                )}
                {item.resume_id && (
                  <span>
                    <FileText size={15} />
                    {resumes.find((r) => r.id === item.resume_id)?.label ||
                      t.resume_id}
                  </span>
                )}
              </div>
              {item.notes && (
                <p className="job-description" dir="auto">
                  {item.notes}
                </p>
              )}
              <div className="application-actions">
                {item.source_url && (
                  <a
                    href={item.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-button"
                  >
                    {t.openListing}
                    <ArrowUpRight size={16} />
                  </a>
                )}
                <button
                  className="secondary-button"
                  onClick={() => setEditor({ application: item })}
                >
                  {t.editApplication}
                </button>
                <button
                  className="icon-button"
                  aria-label={t.deleteApplication}
                  onClick={() => remove(item.id)}
                >
                  <Trash2 size={17} />
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
      {data && data.count > 12 && (
        <div className="pagination">
          <button
            className="secondary-button"
            disabled={!data.previous}
            onClick={() => setPage((p) => p - 1)}
          >
            {common.previous}
          </button>
          <span>
            {number(page, language)} /{" "}
            {number(Math.ceil(data.count / 12), language)}
          </span>
          <button
            className="secondary-button"
            disabled={!data.next}
            onClick={() => setPage((p) => p + 1)}
          >
            {common.next}
          </button>
        </div>
      )}
      {editor && data && (
        <ApplicationEditor
          application={editor.application}
          resumes={resumes}
          language={language}
          onClose={() => setEditor(null)}
          onSaved={() => setRefresh((n) => n + 1)}
        />
      )}
    </div>
  );
}
