"use client";
import {
  ArrowUpRight,
  Bookmark,
  Building2,
  CalendarDays,
  Check,
  MapPin,
  Scale,
  Wallet,
} from "lucide-react";
import { aiDictionary } from "@/lib/ai-i18n";
import { careerDictionary, type CareerCopy } from "@/lib/career-i18n";
import { choice, dictionary, number, relativeDate, salary } from "@/lib/i18n";
import type { Job, Language } from "@/lib/types";

export function CompanyMark({ name }: { name: string }) {
  const color = ["peach", "green", "purple", "blue", "sand"][
    Array.from(name).reduce((sum, char) => sum + char.charCodeAt(0), 0) % 5
  ];
  return (
    <span className={`company-mark ${color}`} aria-hidden="true">
      {name.trim().slice(0, 1).toUpperCase() || <Building2 size={22} />}
    </span>
  );
}
export default function JobCard({
  job,
  language,
  saved,
  compared,
  compareFull,
  onSave,
  onCompare,
  onOpen,
}: {
  job: Job;
  language: Language;
  saved: boolean;
  compared: boolean;
  compareFull: boolean;
  onSave: () => void;
  onCompare: () => void;
  onOpen: () => void;
}) {
  const t = dictionary[language];
  const c = careerDictionary[language];
  return (
    <article className="job-card">
      <div className="job-top">
        <CompanyMark name={job.company.name} />
        <div className="job-heading">
          <button className="job-title" onClick={onOpen} dir="auto">
            {job.title}
          </button>
          <p className="company-name" dir="auto">
            {job.company.name}
          </p>
        </div>
        <button
          className={`icon-button bookmark ${saved ? "selected" : ""}`}
          aria-pressed={saved}
          aria-label={saved ? t.unsave : t.save}
          title={saved ? t.unsave : t.save}
          onClick={onSave}
        >
          <Bookmark size={20} fill={saved ? "currentColor" : "none"} />
        </button>
      </div>
      <div className="job-meta">
        <span>
          <MapPin size={15} />
          {job.location || t.unknown}
        </span>
        <span>
          <CalendarDays size={15} />
          {relativeDate(job.published_at, language)}
        </span>
        <span className="salary">
          <Wallet size={16} />
          {salary(job, language)}
        </span>
      </div>
      <p className="job-description" dir="auto">
        {job.description || t.noDescription}
      </p>
      {job.match_score !== undefined && (
        <div className="match-summary">
          <strong>
            {number(job.match_score, language)}% {c.match}
          </strong>
          <span>
            {job.match_reasons
              ?.map((reason) => c[reason as keyof CareerCopy] || reason)
              .join(" · ")}
          </span>
        </div>
      )}
      {job.ranking_mode &&
        job.semantic_score !== undefined &&
        job.semantic_score > 0.12 && (
          <p className="ranking-explanation">
            {aiDictionary[language].relevance} ·{" "}
            {number(Math.round(job.semantic_score * 100), language)}% ·{" "}
            {job.ranking_mode === "model"
              ? aiDictionary[language].model
              : aiDictionary[language].rankingLocal}
          </p>
        )}
      <div className="job-tags">
        {[job.employment_type, job.workplace, job.experience]
          .filter((v) => v !== "unknown")
          .map((v) => (
            <span className="tag" key={v}>
              {choice(v, t)}
            </span>
          ))}
        {job.category && (
          <span className="tag category-tag">{job.category}</span>
        )}
      </div>
      <div className="job-bottom">
        <div className="job-sources">
          {job.listings.length === 0 && (
            <span className="source-badge">{c.expiredListing}</span>
          )}
          {job.listings.map((listing, index) => (
            <span
              key={`${listing.source}-${index}`}
              className={`source-badge ${listing.source}`}
            >
              <span className="status-dot" />
              {listing.source === "demo" ? t.demo : listing.source_name}
            </span>
          ))}
        </div>
        <div className="job-actions">
          <button
            className={`compare-action ${compared ? "selected" : ""}`}
            onClick={onCompare}
            aria-pressed={compared}
            disabled={!compared && compareFull}
            title={compareFull && !compared ? t.compareLimit : t.addCompare}
          >
            {compared ? <Check size={16} /> : <Scale size={16} />}
            <span>{t.compare}</span>
          </button>
          <button className="detail-action" onClick={onOpen}>
            {t.details}
            <ArrowUpRight size={17} />
          </button>
        </div>
      </div>
    </article>
  );
}
