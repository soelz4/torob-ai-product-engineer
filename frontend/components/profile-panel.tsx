"use client";
import { useEffect, useState } from "react";
import {
  Download,
  FileText,
  LogOut,
  ShieldCheck,
  Trash2,
  Upload,
  UserRound,
} from "lucide-react";
import { api } from "@/lib/api";
import { careerDictionary } from "@/lib/career-i18n";
import type {
  AccountSession,
  AccountUser,
  Profile,
  Resume,
} from "@/lib/career-types";
import { choice, dictionary, number } from "@/lib/i18n";
import type { Facets, Language } from "@/lib/types";

export default function ProfilePanel({
  user,
  language,
  facets,
  onNameChange,
  onSession,
  onSignOut,
  onRecommendations,
}: {
  user: AccountUser;
  language: Language;
  facets: Facets | null;
  onNameChange: (name: string) => void;
  onSession: (session: AccountSession) => void;
  onSignOut: () => void;
  onRecommendations: () => void;
}) {
  const t = careerDictionary[language];
  const common = dictionary[language];
  const [profile, setProfile] = useState<Profile | null>(null);
  const [skills, setSkills] = useState("");
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loadError, setLoadError] = useState("");
  const [retry, setRetry] = useState(0);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [profileMessage, setProfileMessage] = useState("");
  const [profileError, setProfileError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [resumeError, setResumeError] = useState("");
  const [resumeMessage, setResumeMessage] = useState("");
  const [securityError, setSecurityError] = useState("");
  const [securityMessage, setSecurityMessage] = useState("");
  const [securityBusy, setSecurityBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api<Profile>("/api/career/profile/", "GET", undefined, controller.signal),
      api<Resume[]>(
        "/api/career/resumes/",
        "GET",
        undefined,
        controller.signal,
      ),
    ])
      .then(([profile, resumes]) => {
        setProfile(profile);
        setSkills(profile.skills.join(", "));
        setResumes(resumes);
        setLoadError("");
      })
      .catch((error) => {
        if (!controller.signal.aborted) setLoadError(error.message);
      });
    return () => controller.abort();
  }, [retry]);
  const update = <K extends keyof Profile>(field: K, value: Profile[K]) => {
    setDirty(true);
    setProfileMessage("");
    setProfile((previous) =>
      previous ? { ...previous, [field]: value } : previous,
    );
  };
  async function saveProfile(event: React.FormEvent) {
    event.preventDefault();
    if (!profile) return;
    setSaving(true);
    setProfileError("");
    setProfileMessage("");
    try {
      const updated = await api<Profile>("/api/career/profile/", "PATCH", {
        ...profile,
        skills: skills
          .split(/[,،\n]/)
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setProfile(updated);
      setDirty(false);
      setSkills(updated.skills.join(", "));
      onNameChange(updated.full_name);
      setProfileMessage(t.profileSaved);
    } catch (error) {
      setProfileError(error instanceof Error ? error.message : t.error);
    } finally {
      setSaving(false);
    }
  }
  async function uploadResume(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const file = data.get("file");
    if (!(file instanceof File) || !file.size) return;
    setUploading(true);
    setResumeError("");
    setResumeMessage("");
    try {
      const resume = await api<Resume>("/api/career/resumes/", "POST", data);
      setResumes((previous) => [resume, ...previous]);
      form.reset();
      setResumeMessage(t.uploaded);
    } catch (error) {
      setResumeError(error instanceof Error ? error.message : t.error);
    } finally {
      setUploading(false);
    }
  }
  async function removeResume(id: string) {
    if (!window.confirm(t.removeResume)) return;
    setResumeError("");
    setResumeMessage("");
    try {
      await api(`/api/career/resumes/${id}/`, "DELETE");
      setResumes((previous) => previous.filter((r) => r.id !== id));
    } catch (error) {
      setResumeError(error instanceof Error ? error.message : t.error);
    }
  }
  async function changePassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setSecurityBusy(true);
    setSecurityError("");
    setSecurityMessage("");
    try {
      onSession(
        await api<AccountSession>("/api/account/password/change/", "POST", {
          current_password: data.get("current_password"),
          password: data.get("password"),
        }),
      );
      form.reset();
      setSecurityMessage(t.passwordChanged);
    } catch (error) {
      setSecurityError(error instanceof Error ? error.message : t.error);
    } finally {
      setSecurityBusy(false);
    }
  }
  async function deleteAccount(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!window.confirm(t.deleteAccountDesc)) return;
    const data = new FormData(event.currentTarget);
    setSecurityBusy(true);
    setSecurityError("");
    try {
      onSession(
        await api<AccountSession>("/api/account/delete/", "DELETE", {
          password: data.get("password"),
        }),
      );
    } catch (error) {
      setSecurityError(error instanceof Error ? error.message : t.error);
    } finally {
      setSecurityBusy(false);
    }
  }
  if (!profile)
    return (
      <div className="empty-state">
        <UserRound size={36} />
        <p>{loadError || t.loading}</p>
        {loadError && (
          <button
            className="secondary-button"
            onClick={() => setRetry((n) => n + 1)}
          >
            {common.retry}
          </button>
        )}
      </div>
    );
  const field = (
    key:
      | "full_name"
      | "headline"
      | "location"
      | "phone"
      | "portfolio_url"
      | "target_role"
      | "preferred_location"
      | "category",
    maxLength: number,
    label?: string,
    list?: string,
  ) => (
    <label>
      {label || t[key]}
      <input
        value={profile[key]}
        onChange={(event) => update(key, event.target.value)}
        maxLength={maxLength}
        dir={key === "portfolio_url" || key === "phone" ? "ltr" : "auto"}
        type={
          key === "portfolio_url" ? "url" : key === "phone" ? "tel" : "text"
        }
        list={list}
      />
    </label>
  );
  const textArea = (
    key: "summary" | "education" | "work_history",
    rows: number,
    maxLength: number,
  ) => (
    <label className="span-two">
      {t[key]}
      <textarea
        value={profile[key]}
        onChange={(event) => update(key, event.target.value)}
        rows={rows}
        maxLength={maxLength}
        dir="auto"
      />
    </label>
  );
  const preference = (
    key: "experience" | "workplace" | "employment_type",
    options: string[],
  ) => (
    <label>
      {t[key]}
      <select
        value={profile[key]}
        onChange={(event) => update(key, event.target.value)}
      >
        <option value="unknown">{t.noPreference}</option>
        {options.map((value) => (
          <option key={value} value={value}>
            {choice(value, common)}
          </option>
        ))}
      </select>
    </label>
  );
  return (
    <div className="profile-layout">
      <div className="profile-summary">
        <span className="profile-avatar">
          <UserRound size={29} />
        </span>
        <div>
          <h2>{profile.full_name || user.full_name || user.email}</h2>
          <p dir="ltr">{user.email}</p>
          {profile.headline && <p>{profile.headline}</p>}
        </div>
        <button
          className="secondary-button"
          onClick={onRecommendations}
          disabled={dirty}
          title={dirty ? t.saveFirst : undefined}
        >
          {t.recommended}
        </button>
      </div>
      <div className="profile-columns">
        <form className="career-panel career-form" onSubmit={saveProfile}>
          <h2>{t.personal}</h2>
          <div className="field-grid">
            {field("full_name", 150)}
            {field("headline", 200)}
            {field("location", 150, common.location, "profile-locations")}
            {field("phone", 40)}
            {field("portfolio_url", 1000)}
          </div>
          <div className="section-divider" />
          <h2>{t.preferences}</h2>
          <div className="field-grid">
            {field("target_role", 200)}
            {field("preferred_location", 150, undefined, "profile-locations")}
            <label className="span-two">
              {t.skills}
              <textarea
                rows={2}
                placeholder={t.skillsPlaceholder}
                value={skills}
                onChange={(e) => {
                  setSkills(e.target.value);
                  setDirty(true);
                  setProfileMessage("");
                }}
                dir="auto"
                maxLength={2000}
              />
            </label>
            {field("category", 150, common.category, "profile-categories")}
            <datalist id="profile-locations">
              {facets?.locations.map((option) => (
                <option value={option} key={option} />
              ))}
            </datalist>
            <datalist id="profile-categories">
              {facets?.categories.map((option) => (
                <option value={option} key={option} />
              ))}
            </datalist>
            {preference("experience", ["entry", "mid", "senior", "lead"])}
            {preference("workplace", ["onsite", "hybrid", "remote"])}
            {preference("employment_type", [
              "full_time",
              "part_time",
              "contract",
              "internship",
            ])}
            <label>
              {t.salary_min}
              <input
                type="number"
                min="0"
                step="0.1"
                max="1000000"
                value={
                  profile.salary_min === null ? "" : profile.salary_min / 1e6
                }
                onChange={(e) =>
                  update(
                    "salary_min",
                    e.target.value === ""
                      ? null
                      : Math.round(Number(e.target.value) * 1e6),
                  )
                }
              />
              <small>{t.salaryHint}</small>
            </label>
          </div>
          <details className="account-details profile-more">
            <summary>{t.background}</summary>
            <div className="field-grid">
              {textArea("summary", 4, 2000)}
              {textArea("work_history", 4, 4000)}
              {textArea("education", 3, 2000)}
            </div>
          </details>
          {profileError && (
            <p role="alert" className="form-error">
              {profileError}
            </p>
          )}
          {profileMessage && (
            <p role="status" className="form-success">
              {profileMessage}
            </p>
          )}
          <button type="submit" className="primary-button" disabled={saving}>
            {saving ? t.saving : t.saveChanges}
          </button>
        </form>
        <div className="profile-sidebar">
          <section className="career-panel">
            <h2>
              <FileText size={20} />
              {t.resumes}
            </h2>
            <p className="muted">{t.resumePrivacy}</p>
            <form className="career-form resume-upload" onSubmit={uploadResume}>
              <label>
                {t.resumeLabel}
                <input name="label" maxLength={150} />
              </label>
              <label>
                {t.resumeFile}
                <input
                  type="file"
                  name="file"
                  accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  required
                />
              </label>
              <button
                className="primary-button"
                type="submit"
                disabled={uploading || resumes.length >= 5}
              >
                <Upload size={17} />
                {uploading ? t.uploading : t.uploadResume}
              </button>
            </form>
            {resumeError && (
              <p className="form-error" role="alert">
                {resumeError}
              </p>
            )}
            {resumeMessage && (
              <p className="form-success" role="status">
                {resumeMessage}
              </p>
            )}
            {resumes.length === 0 ? (
              <p className="muted">{t.noResumes}</p>
            ) : (
              <ul className="resume-list">
                {resumes.map((resume) => (
                  <li key={resume.id}>
                    <FileText size={21} />
                    <div>
                      <strong dir="auto">{resume.label}</strong>
                      <small>
                        {resume.original_name} ·{" "}
                        {number(
                          Math.max(1, Math.round(resume.size / 1024)),
                          language,
                        )}{" "}
                        KB
                      </small>
                    </div>
                    <a
                      className="icon-button"
                      href={`/api/career/resumes/${resume.id}/download/`}
                      aria-label={t.download}
                      title={t.download}
                    >
                      <Download size={18} />
                    </a>
                    <button
                      type="button"
                      className="icon-button"
                      onClick={() => removeResume(resume.id)}
                      aria-label={t.delete}
                      title={t.delete}
                    >
                      <Trash2 size={17} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className="career-panel">
            <h2>
              <ShieldCheck size={20} />
              {t.account}
            </h2>
            <p className="muted">{t.accountDesc}</p>
            <details className="account-details">
              <summary>{t.changePassword}</summary>
              <form className="career-form" onSubmit={changePassword}>
                <label>
                  {t.currentPassword}
                  <input
                    type="password"
                    name="current_password"
                    autoComplete="current-password"
                    required
                    maxLength={128}
                  />
                </label>
                <label>
                  {t.newPassword}
                  <input
                    type="password"
                    name="password"
                    autoComplete="new-password"
                    required
                    minLength={8}
                    maxLength={128}
                  />
                </label>
                <button
                  type="submit"
                  className="secondary-button"
                  disabled={securityBusy}
                >
                  {t.changePassword}
                </button>
              </form>
            </details>
            <button className="secondary-button" onClick={onSignOut}>
              <LogOut size={17} />
              {t.signOut}
            </button>
            <details className="account-details danger-zone">
              <summary>{t.deleteAccount}</summary>
              <p className="muted">{t.deleteAccountDesc}</p>
              <form className="career-form" onSubmit={deleteAccount}>
                <label>
                  {t.confirmPassword}
                  <input
                    type="password"
                    name="password"
                    autoComplete="current-password"
                    required
                    maxLength={128}
                  />
                </label>
                <button
                  className="danger-button"
                  type="submit"
                  disabled={securityBusy}
                >
                  {t.confirmDeleteAccount}
                </button>
              </form>
            </details>
            {securityError && (
              <p className="form-error" role="alert">
                {securityError}
              </p>
            )}
            {securityMessage && (
              <p className="form-success" role="status">
                {securityMessage}
              </p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
