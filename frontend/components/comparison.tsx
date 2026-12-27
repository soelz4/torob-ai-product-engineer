import { X, Scale, Sparkles } from "lucide-react";
import { aiDictionary } from "@/lib/ai-i18n";
import { choice, dictionary, relativeDate, salary } from "@/lib/i18n";
import type { Job, Language } from "@/lib/types";
import { CompanyMark } from "./job-card";

export default function Comparison({
  jobs,
  language,
  onRemove,
  onOpen,
  onExplore,
  onAnalyze,
}: {
  jobs: Job[];
  language: Language;
  onRemove: (id: number) => void;
  onOpen: (job: Job) => void;
  onExplore: () => void;
  onAnalyze: () => void;
}) {
  const t = dictionary[language];
  if (jobs.length < 2)
    return (
      <div className="empty-state">
        <Scale size={42} />
        <h2>{t.compareEmpty}</h2>
        <p>{t.compareEmptyDesc}</p>
        {jobs.length === 1 && (
          <button
            className="secondary-button"
            onClick={() => onRemove(jobs[0].id)}
          >
            {t.removeCompare} <X size={16} />
          </button>
        )}
        <button className="primary-button" onClick={onExplore}>
          {t.explore}
        </button>
      </div>
    );
  const rows = [
    [t.company, (j: Job) => j.company.name],
    [t.location, (j: Job) => j.location || t.unknown],
    [t.salary, (j: Job) => salary(j, language)],
    [t.employment_type, (j: Job) => choice(j.employment_type, t)],
    [t.experience, (j: Job) => choice(j.experience, t)],
    [t.workplace, (j: Job) => choice(j.workplace, t)],
    [t.category, (j: Job) => j.category || t.unknown],
    [t.days, (j: Job) => relativeDate(j.published_at, language)],
    [
      t.source,
      (j: Job) =>
        j.listings
          .map((l) => (l.source === "demo" ? t.demo : l.source_name))
          .join(" · "),
    ],
  ] as const;
  return (
    <div className="comparison-section">
      <div className="comparison-analysis-action">
        <button className="primary-button" onClick={onAnalyze}>
          <Sparkles size={18} />
          {aiDictionary[language].comparisonAction}
        </button>
      </div>
      <div className="comparison-wrap">
        <table className="comparison-table">
          <thead>
            <tr>
              <th></th>
              {jobs.map((job) => (
                <th key={job.id}>
                  <button
                    className="icon-button"
                    onClick={() => onRemove(job.id)}
                    aria-label={t.removeCompare}
                  >
                    <X size={18} />
                  </button>
                  <CompanyMark name={job.company.name} />
                  <button
                    className="job-title"
                    onClick={() => onOpen(job)}
                    dir="auto"
                  >
                    {job.title}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, render]) => (
              <tr key={label}>
                <th>{label}</th>
                {jobs.map((job) => (
                  <td key={job.id} dir="auto">
                    {render(job)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
