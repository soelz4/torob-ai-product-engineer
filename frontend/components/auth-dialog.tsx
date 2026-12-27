"use client";
import { useEffect, useRef, useState } from "react";
import { Radar, X } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { careerDictionary } from "@/lib/career-i18n";
import type { AccountSession } from "@/lib/career-types";
import type { Language } from "@/lib/types";

export type AuthMode = "login" | "register" | "forgot" | "reset";
export default function AuthDialog({
  language,
  initialMode,
  resetEnabled,
  resetCredentials,
  onClose,
  onComplete,
}: {
  language: Language;
  initialMode: AuthMode;
  resetEnabled: boolean;
  resetCredentials?: { uid: string; token: string };
  onClose: () => void;
  onComplete: (session: AccountSession) => Promise<void> | void;
}) {
  const t = careerDictionary[language];
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");
  useEffect(() => {
    dialog.current?.showModal();
    dialog.current?.querySelector("input")?.focus();
  }, []);
  function switchMode(next: AuthMode) {
    setMode(next);
    setError("");
    setFieldErrors({});
    setNotice("");
    setPassword("");
  }
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setFieldErrors({});
    setNotice("");
    try {
      if (mode === "forgot") {
        await api("/api/account/password/reset/", "POST", { email });
        setNotice(t.resetSent);
      } else if (mode === "reset" && resetCredentials) {
        await api("/api/account/password/reset/confirm/", "POST", {
          ...resetCredentials,
          password,
        });
        switchMode("login");
        setNotice(t.resetComplete);
        window.history.replaceState(null, "", window.location.pathname);
      } else {
        const session = await api<AccountSession>(
          `/api/account/${mode === "register" ? "register" : "login"}/`,
          "POST",
          {
            email,
            password,
            ...(mode === "register" ? { full_name: name } : {}),
          },
        );
        await onComplete(session);
        onClose();
      }
    } catch (error) {
      if (error instanceof ApiError) {
        setFieldErrors(error.fields);
        setError(
          error.fields.detail ||
            (!error.fields.email &&
            !error.fields.password &&
            !error.fields.full_name
              ? error.message
              : ""),
        );
      } else setError(error instanceof Error ? error.message : t.error);
    } finally {
      setBusy(false);
    }
  }
  const heading =
    mode === "register"
      ? t.signUp
      : mode === "login"
        ? t.signIn
        : t.resetPassword;
  return (
    <dialog
      ref={dialog}
      className="job-dialog auth-dialog"
      aria-labelledby="auth-title"
      aria-describedby="auth-description"
      onCancel={onClose}
    >
      <div className="dialog-inner">
        <button
          className="icon-button dialog-close"
          onClick={onClose}
          aria-label={language === "fa" ? "بستن" : "Close"}
        >
          <X size={21} />
        </button>
        <span className="brand-mark">
          <Radar size={25} />
        </span>
        <h2 id="auth-title">{heading}</h2>
        <p className="muted" id="auth-description">
          {t.loginPromptDesc}
        </p>
        <form className="career-form" onSubmit={submit}>
          {mode === "register" && (
            <label>
              {t.full_name}
              <input
                autoComplete="name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={150}
                aria-invalid={!!fieldErrors.full_name}
                aria-describedby={
                  fieldErrors.full_name ? "auth-name-error" : undefined
                }
              />
              {fieldErrors.full_name && (
                <small className="field-error" id="auth-name-error">
                  {fieldErrors.full_name}
                </small>
              )}
            </label>
          )}
          {mode !== "reset" && (
            <label>
              {t.email}
              <input
                type="email"
                autoComplete="email"
                dir="ltr"
                required
                maxLength={150}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={!!fieldErrors.email}
                aria-describedby={
                  fieldErrors.email ? "auth-email-error" : undefined
                }
              />
              {fieldErrors.email && (
                <small className="field-error" id="auth-email-error">
                  {fieldErrors.email}
                </small>
              )}
            </label>
          )}
          {mode !== "forgot" && (
            <label>
              {mode === "reset" ? t.newPassword : t.password}
              <input
                type="password"
                autoComplete={
                  mode === "login" ? "current-password" : "new-password"
                }
                required
                minLength={mode === "login" ? undefined : 8}
                maxLength={128}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={!!fieldErrors.password}
                aria-describedby={
                  fieldErrors.password ? "auth-password-error" : undefined
                }
              />
              {fieldErrors.password && (
                <small className="field-error" id="auth-password-error">
                  {fieldErrors.password}
                </small>
              )}
            </label>
          )}
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          {notice && (
            <p className="form-success" role="status">
              {notice}
            </p>
          )}
          <button type="submit" className="primary-button" disabled={busy}>
            {busy ? t.loading : mode === "forgot" ? t.resetEmail : heading}
          </button>
        </form>
        {mode === "login" && resetEnabled && (
          <button className="text-button" onClick={() => switchMode("forgot")}>
            {t.forgot}
          </button>
        )}
        {mode !== "reset" && (
          <div className="auth-switch">
            <span>{mode === "login" ? t.needAccount : t.haveAccount}</span>
            <button
              className="text-button"
              onClick={() =>
                switchMode(mode === "login" ? "register" : "login")
              }
            >
              {mode === "login" ? t.signUp : t.signIn}
            </button>
          </div>
        )}
      </div>
    </dialog>
  );
}
