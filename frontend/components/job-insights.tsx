"use client";

import { useEffect, useState } from "react";
import { ChevronDown, Sparkles, Target } from "lucide-react";
import { api } from "@/lib/api";
import { aiDictionary } from "@/lib/ai-i18n";
import type { JobInsight } from "@/lib/ai";
import { dictionary, number } from "@/lib/i18n";
import type { Job, Language } from "@/lib/types";

export default function JobInsights({
  job,
  language,
  onAnalyze,
  onOpenJob,
}: {
  job: Job;
  language: Language;
  onAnalyze: () => void;
  onOpenJob: (id: number) => void;
}) {
  const t = aiDictionary[language];
  const common = dictionary[language];
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<JobInsight | null>(null);
  const [error, setError] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    if (!open || data) return;
    const controller = new AbortController();
    api<JobInsight>(
      `/api/ai/jobs/${job.id}/`,
      "GET",
      undefined,
      controller.signal,
    )
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [open, job.id, refresh, data]);
  const money = (value: number) =>
    `${number(Math.round(value / 1e5) / 10, language)} ${common.million}`;
  const estimate = data?.salary_estimate;
  return (
    <section className="ai-insight-panel">
      <div className="ai-insight-heading">
        <button
          type="button"
          className="ai-disclosure"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          <Sparkles size={20} />
          <span>{t.insights}</span>
          <ChevronDown size={18} />
        </button>
        <button className="secondary-button" onClick={onAnalyze}>
          <Target size={17} />
          {t.analysisForJob}
        </button>
      </div>
      {open && (
        <div className="ai-insight-content entrance">
          <p className="muted">{t.insightsDesc}</p>
          {error && (
            <p className="form-error" role="alert">
              {t.error}{" "}
              <button
                className="text-button"
                onClick={() => {
                  setError(false);
                  setRefresh((n) => n + 1);
                }}
              >
                {common.retry}
              </button>
            </p>
          )}
          {!data && !error && (
            <p role="status" className="muted">
              {common.loading}
            </p>
          )}
          {data && (
            <>
              <span className="ai-mode">
                <Sparkles size={14} />
                {data.mode === "model" ? t.model : t.local}
              </span>
              <div>
                <h3>{t.summary}</h3>
                {data.summary.length ? (
                  <ul className="ai-evidence-list">
                    {data.summary.map((text, i) => (
                      <li key={i} dir="auto">
                        {text}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">{t.noEvidence}</p>
                )}
              </div>
              <div>
                <h3>{t.skills}</h3>
                {data.skills.length ? (
                  <div className="ai-skill-list">
                    {data.skills.map((skill) => (
                      <details key={skill.name}>
                        <summary>{skill.name}</summary>
                        <p dir="auto">{skill.evidence}</p>
                      </details>
                    ))}
                  </div>
                ) : (
                  <p className="muted">{t.noEvidence}</p>
                )}
              </div>
              {data.responsibilities.length > 0 && (
                <div>
                  <h3>{t.responsibilities}</h3>
                  <ul className="ai-evidence-list">
                    {data.responsibilities.map((text, i) => (
                      <li dir="auto" key={i}>
                        {text}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {estimate && (
                <div className="salary-estimate">
                  <h3>{t.salaryEstimate}</h3>
                  {estimate.minimum !== null &&
                  estimate.maximum !== null &&
                  estimate.median !== null ? (
                    <>
                      <strong>
                        {money(estimate.minimum)} – {money(estimate.maximum)}
                      </strong>
                      <p>
                        {t.median} · {money(estimate.median)}
                      </p>
                      <p className="muted">{t.salaryEstimateDesc}</p>
                    </>
                  ) : (
                    <p className="muted">{t.insufficientSalary}</p>
                  )}
                  <p className="muted">
                    {number(estimate.sample_count, language)} {t.samples} ·{" "}
                    {t[estimate.cohort as keyof typeof t] || estimate.cohort}
                  </p>
                </div>
              )}
              {data.duplicates.length > 0 && (
                <div>
                  <h3>{t.duplicates}</h3>
                  <div className="ai-related-list">
                    {data.duplicates.map((duplicate) => (
                      <button
                        className="secondary-button"
                        key={duplicate.job_id}
                        onClick={() => onOpenJob(duplicate.job_id)}
                      >
                        <span dir="auto">{duplicate.title}</span>
                        <small>
                          {duplicate.status === "confirmed"
                            ? t.confirmedDuplicate
                            : t.pendingDuplicate}
                        </small>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
