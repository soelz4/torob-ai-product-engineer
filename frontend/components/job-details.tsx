"use client";
import { useEffect, useRef } from "react";
import {
  ArrowUpRight,
  Bookmark,
  BriefcaseBusiness,
  Building2,
  MapPin,
  X,
} from "lucide-react";
import { careerDictionary } from "@/lib/career-i18n";
import { choice, dictionary, salary } from "@/lib/i18n";
import type { Company, Job, Language } from "@/lib/types";
import { CompanyMark } from "./job-card";
import JobInsights from "./job-insights";

export default function JobDetails({
  job,
  company,
  language,
  saved,
  onClose,
  onSave,
  onCompany,
  onCompanyJobs,
  onTrack,
  onAnalyze,
  onOpenJob,
}: {
  job: Job;
  company: Company | null;
  language: Language;
  saved: boolean;
  onClose: () => void;
  onSave: () => void;
  onCompany: () => void;
  onCompanyJobs: () => void;
  onTrack: () => void;
  onAnalyze: () => void;
  onOpenJob: (id: number) => void;
}) {
  const t = dictionary[language];
  const c = careerDictionary[language];
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  const sourceLinks = job.listings.filter((listing) => listing.url);
  return (
    <dialog
      ref={dialog}
      className="job-dialog"
      aria-labelledby="job-details-title"
      onCancel={onClose}
      onClick={(event) => {
        if (event.target === dialog.current) onClose();
      }}
    >
      <div className="dialog-inner">
        <button
          className="icon-button dialog-close"
          onClick={onClose}
          aria-label={t.close}
        >
          <X size={22} />
        </button>
        <div className="job-top">
          <CompanyMark name={job.company.name} />
          <div>
            <h2 dir="auto" id="job-details-title">
              {job.title}
            </h2>
            <button className="text-button" onClick={onCompany}>
              {job.company.name}
            </button>
          </div>
        </div>
        <div className="job-meta">
          <span>
            <MapPin size={16} />
            {job.location || t.unknown}
          </span>
          <span>{choice(job.employment_type, t)}</span>
          <span>{choice(job.workplace, t)}</span>
        </div>
        <div className="detail-salary">
          <small>{t.salary}</small>
          <strong>{salary(job, language)}</strong>
        </div>
        <JobInsights
          job={job}
          language={language}
          onAnalyze={onAnalyze}
          onOpenJob={onOpenJob}
        />
        <section>
          <h3>{t.aboutJob}</h3>
          <p className="detail-description" dir="auto">
            {job.description || t.noDescription}
          </p>
        </section>
        <section className="company-panel">
          <h3>
            <Building2 size={18} />
            {t.aboutCompany}
          </h3>
          <strong dir="auto">{job.company.name}</strong>
          <p dir="auto">
            {company?.description || job.company.description || t.noDescription}
          </p>
          {company?.active_jobs !== undefined && (
            <p>
              {company.active_jobs} {t.jobsAt}
            </p>
          )}
          {(company?.website || job.company.website) && (
            <a
              className="text-button"
              href={company?.website || job.company.website}
              target="_blank"
              rel="noreferrer"
            >
              {company?.website || job.company.website}
            </a>
          )}
          <button className="secondary-button" onClick={onCompanyJobs}>
            {t.viewCompany}
          </button>
        </section>
        <div className="dialog-actions">
          {sourceLinks.length ? (
            sourceLinks.map((listing, i) => (
              <a
                key={`${listing.source}-${i}`}
                className="primary-button"
                href={listing.url}
                target="_blank"
                rel="noreferrer"
              >
                {t.apply} · {listing.source_name}
                <ArrowUpRight size={17} />
              </a>
            ))
          ) : (
            <span className="muted">
              {job.listings.length === 0 ? c.expiredListing : t.demoListing}
            </span>
          )}
          <button className="secondary-button" onClick={onSave}>
            <Bookmark size={18} fill={saved ? "currentColor" : "none"} />
            {saved ? t.unsave : t.save}
          </button>
          <button className="secondary-button" onClick={onTrack}>
            <BriefcaseBusiness size={18} />
            {c.trackApplication}
          </button>
        </div>
      </div>
    </dialog>
  );
}
