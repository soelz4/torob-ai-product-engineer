"use client";

import { useEffect, useRef, useState } from "react";
import { Bell, BellOff, Pencil, Search, Trash2, X } from "lucide-react";
import { api } from "@/lib/api";
import { aiDictionary } from "@/lib/ai-i18n";
import { alertDictionary } from "@/lib/alert-i18n";
import type { SavedSearch } from "@/lib/career-types";
import { choice, dictionary, number } from "@/lib/i18n";
import type { Facets, Filters, Language } from "@/lib/types";

type SearchProps = { language: Language; facets: Facets | null };

function SearchCriteria({
  filters,
  language,
  facets,
}: SearchProps & { filters: Partial<Filters> }) {
  const t = dictionary[language];
  const criteria = Object.entries(filters).filter(
    ([key, value]) =>
      value && key !== "ordering" && !(key === "mode" && value === "keyword"),
  );
  function displayValue(key: string, value: string) {
    switch (key) {
      case "mode":
        return (
          aiDictionary[language][value as "keyword" | "hybrid" | "semantic"] ||
          value
        );
      case "company":
        return (
          facets?.companies.find((company) => String(company.value) === value)
            ?.label || value
        );
      case "source":
        return (
          facets?.sources.find((source) => source.value === value)?.label ||
          value
        );
      case "days":
        return choice(`day${value}`, t);
      case "salary_min":
      case "salary_max":
        return `${number(Number(value) / 1e6, language)} ${t.million}`;
      default:
        return choice(value, t);
    }
  }
  return (
    <div className="search-criteria">
      {criteria.length ? (
        criteria.map(([key, value]) => (
          <span key={key} dir="auto">
            {key === "q"
              ? value
              : `${key === "mode" ? aiDictionary[language].mode : choice(key, t)}: ${displayValue(key, value)}`}
          </span>
        ))
      ) : (
        <span>{alertDictionary[language].allJobs}</span>
      )}
    </div>
  );
}

export function SaveSearchDialog({
  filters,
  search,
  language,
  facets,
  onClose,
  onSaved,
}: SearchProps & {
  filters: Partial<Filters>;
  search?: SavedSearch;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = alertDictionary[language];
  const common = dictionary[language];
  const dialog = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState(
    search?.name || (filters.q || filters.location || "").slice(0, 100),
  );
  const [enabled, setEnabled] = useState(search?.alerts_enabled ?? true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(
        search ? `/api/career/searches/${search.id}/` : "/api/career/searches/",
        search ? "PATCH" : "POST",
        {
          name: name.trim(),
          alerts_enabled: enabled,
          ...(search ? {} : { filters }),
        },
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
      className="job-dialog auth-dialog"
      aria-labelledby="search-dialog-title"
      onCancel={(event) => {
        if (busy) event.preventDefault();
        else onClose();
      }}
    >
      <div className="dialog-inner">
        <button
          className="icon-button dialog-close"
          aria-label={common.close}
          disabled={busy}
          onClick={onClose}
        >
          <X size={21} />
        </button>
        <h2 id="search-dialog-title">{search ? t.editSearch : t.saveSearch}</h2>
        <form className="career-form" onSubmit={submit}>
          <label>
            {t.searchName}
            <input
              required
              maxLength={100}
              value={name}
              onChange={(event) => setName(event.target.value)}
              dir="auto"
            />
          </label>
          <SearchCriteria
            filters={filters}
            language={language}
            facets={facets}
          />
          <label className="alert-checkbox">
            <input
              type="checkbox"
              checked={enabled}
              onChange={(event) => setEnabled(event.target.checked)}
            />
            {t.alertsEnabled}
          </label>
          <p className="muted">{t.alertHint}</p>
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <button
            type="submit"
            className="primary-button"
            disabled={busy || !name.trim()}
          >
            {t.save}
          </button>
        </form>
      </div>
    </dialog>
  );
}

export default function SavedSearches({
  language,
  facets,
  onOpen,
  onExplore,
}: SearchProps & {
  onOpen: (filters: Partial<Filters>) => void;
  onExplore: () => void;
}) {
  const t = alertDictionary[language];
  const common = dictionary[language];
  const [data, setData] = useState<SavedSearch[] | null>(null);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState<number | null>(null);
  const [editing, setEditing] = useState<SavedSearch | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    api<SavedSearch[]>(
      "/api/career/searches/",
      "GET",
      undefined,
      controller.signal,
    )
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) setError(t.error);
      });
    return () => controller.abort();
  }, [refresh, t.error]);
  async function mutate(search: SavedSearch, method: "DELETE" | "PATCH") {
    if (method === "DELETE" && !window.confirm(t.deleteConfirm)) return;
    setBusy(search.id);
    setError("");
    try {
      if (method === "DELETE") {
        await api(`/api/career/searches/${search.id}/`, method);
        setData(
          (items) => items?.filter((item) => item.id !== search.id) || [],
        );
      } else {
        const updated = await api<SavedSearch>(
          `/api/career/searches/${search.id}/`,
          method,
          { alerts_enabled: !search.alerts_enabled },
        );
        setData(
          (items) =>
            items?.map((item) => (item.id === search.id ? updated : item)) ||
            [],
        );
      }
    } catch (error) {
      setError(error instanceof Error ? error.message : t.error);
    } finally {
      setBusy(null);
    }
  }
  return (
    <div className="career-list">
      {error && (
        <p className="form-error" role="alert">
          {error}{" "}
          <button
            className="text-button"
            onClick={() => {
              setError("");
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
      {data?.length === 0 && (
        <div className="empty-state">
          <Search size={42} />
          <h2>{t.searchEmpty}</h2>
          <p>{t.searchEmptyDesc}</p>
          <button className="primary-button" onClick={onExplore}>
            {common.explore}
          </button>
        </div>
      )}
      {data?.map((search) => (
        <article className="career-panel saved-search-card" key={search.id}>
          <div className="search-card-heading">
            <h2 dir="auto">{search.name}</h2>
            <span className="muted alert-state">
              {search.alerts_enabled ? (
                <Bell size={16} />
              ) : (
                <BellOff size={16} />
              )}{" "}
              {search.alerts_enabled ? t.alertsOn : t.alertsOff}
            </span>
          </div>
          <SearchCriteria
            filters={search.filters}
            language={language}
            facets={facets}
          />
          <div className="application-actions">
            <button
              className="primary-button"
              onClick={() => onOpen(search.filters)}
            >
              <Search size={17} />
              {t.openSearch}
            </button>
            <button
              className="secondary-button"
              disabled={busy !== null}
              onClick={() => mutate(search, "PATCH")}
            >
              {search.alerts_enabled ? (
                <BellOff size={17} />
              ) : (
                <Bell size={17} />
              )}{" "}
              {search.alerts_enabled ? t.disableAlerts : t.enableAlerts}
            </button>
            <button
              className="icon-button"
              disabled={busy !== null}
              onClick={() => setEditing(search)}
              aria-label={t.editSearch}
              title={t.editSearch}
            >
              <Pencil size={17} />
            </button>
            <button
              className="icon-button"
              disabled={busy !== null}
              onClick={() => mutate(search, "DELETE")}
              aria-label={t.deleteSearch}
              title={t.deleteSearch}
            >
              <Trash2 size={17} />
            </button>
          </div>
        </article>
      ))}
      {editing && (
        <SaveSearchDialog
          search={editing}
          filters={editing.filters}
          language={language}
          facets={facets}
          onClose={() => setEditing(null)}
          onSaved={() => setRefresh((n) => n + 1)}
        />
      )}
    </div>
  );
}
