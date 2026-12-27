"use client";

import { useEffect, useState } from "react";
import {
  Bell,
  CalendarDays,
  Check,
  CheckCheck,
  RefreshCw,
  Search,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { alertDictionary } from "@/lib/alert-i18n";
import type { Application, CareerAlert, Page } from "@/lib/career-types";
import { dictionary, number } from "@/lib/i18n";
import type { Job, Language } from "@/lib/types";

export default function AlertInbox({
  language,
  onJob,
  onApplication,
  onRead,
}: {
  language: Language;
  onJob: (job: Job) => void;
  onApplication: (application: Application) => void;
  onRead: () => void;
}) {
  const t = alertDictionary[language];
  const common = dictionary[language];
  const [unread, setUnread] = useState(false);
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [data, setData] = useState<Page<CareerAlert> | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams({ page: String(page), page_size: "15" });
    if (unread) query.set("read_at__isnull", "true");
    api<Page<CareerAlert>>(
      `/api/career/alerts/?${query}`,
      "GET",
      undefined,
      controller.signal,
    )
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) setError(t.error);
      });
    return () => controller.abort();
  }, [page, unread, refresh, t.error]);
  function reload() {
    setError("");
    setPage(1);
    setRefresh((n) => n + 1);
    onRead();
  }
  async function mark(alert?: CareerAlert, open = false) {
    setBusy(true);
    setError("");
    try {
      if (!alert || !alert.read_at) {
        await api(
          `/api/career/alerts/${alert ? `${alert.id}/read` : "read-all"}/`,
          "POST",
        );
        reload();
      }
      if (open && alert) {
        if (alert.kind === "job_match") {
          if (!alert.job_id) {
            setError(t.unavailable);
            return;
          }
          onJob(await api<Job>(`/api/jobs/${alert.job_id}/`));
        } else {
          if (!alert.application_id) {
            setError(t.noApplication);
            return;
          }
          onApplication(
            await api<Application>(
              `/api/career/applications/${alert.application_id}/`,
            ),
          );
        }
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 404 && open) {
        setError(alert?.kind === "job_match" ? t.unavailable : t.noApplication);
      } else setError(t.error);
    } finally {
      setBusy(false);
    }
  }
  const date = new Intl.DateTimeFormat(language === "fa" ? "fa-IR" : "en-US", {
    dateStyle: "medium",
    timeZone: "Asia/Tehran",
  });
  return (
    <div className="career-list">
      <div className="alert-toolbar">
        <div className="section-tabs" role="group" aria-label={t.alerts}>
          <button
            className={!unread ? "active" : ""}
            aria-pressed={!unread}
            onClick={() => {
              setUnread(false);
              setPage(1);
              setData(null);
              setRefresh((n) => n + 1);
            }}
          >
            {t.all}
          </button>
          <button
            className={unread ? "active" : ""}
            aria-pressed={unread}
            onClick={() => {
              setUnread(true);
              setPage(1);
              setData(null);
              setRefresh((n) => n + 1);
            }}
          >
            {t.unread}
          </button>
        </div>
        <div className="alert-toolbar-actions">
          <button
            className="secondary-button"
            disabled={busy}
            onClick={() => mark()}
          >
            <CheckCheck size={18} />
            {t.markAllRead}
          </button>
          <button
            className="icon-button"
            onClick={reload}
            aria-label={t.refresh}
            title={t.refresh}
          >
            <RefreshCw size={18} />
          </button>
        </div>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {!data && !error && (
        <p className="muted" role="status">
          {common.loading}
        </p>
      )}
      {data?.count === 0 && (
        <div className="empty-state">
          <Bell size={42} />
          <h2>{t.emptyAlerts}</h2>
          <p>{t.emptyAlertsDesc}</p>
        </div>
      )}
      {data?.results.map((alert) => (
        <article
          className={`career-panel notification-card ${alert.read_at ? "" : "notification-unread"}`}
          key={alert.id}
        >
          <div className="notification-icon">
            {alert.kind === "job_match" ? (
              <Search size={20} />
            ) : (
              <CalendarDays size={20} />
            )}
          </div>
          <div className="notification-content">
            <div className="notification-meta">
              <span>{t[alert.kind]}</span>
              <span>{date.format(new Date(alert.created_at))}</span>
              <span>{alert.read_at ? t.read : t.unread}</span>
            </div>
            <h2 dir="auto">{alert.title}</h2>
            <p className="muted" dir="auto">
              {alert.company_name}
              {alert.search_name && ` · ${alert.search_name}`}
              {alert.due_on &&
                ` · ${date.format(new Date(`${alert.due_on}T12:00:00+03:30`))}`}
            </p>
            <div className="application-actions">
              <button
                className="secondary-button"
                disabled={busy}
                onClick={() => mark(alert, true)}
              >
                {alert.kind === "job_match"
                  ? common.details
                  : t.openApplication}
              </button>
              {!alert.read_at && (
                <button
                  className="text-button"
                  disabled={busy}
                  onClick={() => mark(alert)}
                >
                  <Check size={17} />
                  {t.markRead}
                </button>
              )}
            </div>
          </div>
        </article>
      ))}
      {data && data.count > 15 && (
        <div className="pagination">
          <button
            className="secondary-button"
            disabled={!data.previous || busy}
            onClick={() => setPage((p) => p - 1)}
          >
            {common.previous}
          </button>
          <span>
            {number(page, language)} /{" "}
            {number(Math.ceil(data.count / 15), language)}
          </span>
          <button
            className="secondary-button"
            disabled={!data.next || busy}
            onClick={() => setPage((p) => p + 1)}
          >
            {common.next}
          </button>
        </div>
      )}
    </div>
  );
}
