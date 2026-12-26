"use client";
import { ChevronDown, SlidersHorizontal, X } from "lucide-react";
import { choice, dictionary, number } from "@/lib/i18n";
import type { Facets, Filters, Language, Option } from "@/lib/types";

const staticChoices: Partial<Record<keyof Filters, string[]>> = {
  employment_type: ["full_time", "part_time", "contract", "internship"],
  experience: ["entry", "mid", "senior", "lead"],
  workplace: ["onsite", "hybrid", "remote"],
  days: ["1", "3", "7", "14", "30"],
};

export default function FilterPanel({
  language,
  filters,
  facets,
  onChange,
  onClear,
  open,
  onClose,
}: {
  language: Language;
  filters: Filters;
  facets: Facets | null;
  onChange: (key: keyof Filters, value: string) => void;
  onClear: () => void;
  open: boolean;
  onClose: () => void;
}) {
  const t = dictionary[language];
  const select = (key: keyof Filters, options: Option[]) => (
    <label className="filter-field" key={key}>
      <span>{choice(key, t)}</span>
      <div className="select-wrap">
        <select
          value={filters[key]}
          onChange={(event) => onChange(key, event.target.value)}
        >
          <option value="">{t.any}</option>
          {options.map((option) => (
            <option value={option.value} key={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown size={16} />
      </div>
    </label>
  );
  const values = (items: string[]) =>
    items.map((value) => ({ value, label: value }));
  return (
    <aside className={`filters ${open ? "mobile-open" : ""}`}>
      <div className="filters-heading">
        <div>
          <SlidersHorizontal size={19} />
          <h2>{t.filters}</h2>
        </div>
        <button className="text-button" onClick={onClear}>
          {t.clear}
        </button>
        <button
          className="icon-button mobile-close"
          onClick={onClose}
          aria-label={t.close}
        >
          <X size={20} />
        </button>
      </div>
      <div className="filters-body">
        {select("location", values(facets?.locations || []))}
        {select("category", values(facets?.categories || []))}
        {Object.entries(staticChoices).map(([key, options]) =>
          select(
            key as keyof Filters,
            options.map((value) => ({
              value,
              label: choice(key === "days" ? `day${value}` : value, t),
            })),
          ),
        )}
        <div className="salary-filter">
          <span>
            {t.salary} ({t.million})
          </span>
          <div className="salary-fields">
            {(["salary_min", "salary_max"] as const).map((key) => (
              <label key={key}>
                <span>{t[key]}</span>
                <input
                  type="number"
                  min="0"
                  step="1"
                  placeholder="0"
                  value={filters[key] === "" ? "" : Number(filters[key]) / 1e6}
                  onChange={(e) =>
                    onChange(
                      key,
                      e.target.value === ""
                        ? ""
                        : String(Math.max(0, Number(e.target.value)) * 1e6),
                    )
                  }
                />
              </label>
            ))}
          </div>
        </div>
        {select("company", facets?.companies || [])}
        {select(
          "source",
          (facets?.sources || []).map((option) => ({
            ...option,
            label: `${option.value === "demo" ? t.demo : option.label} (${number(option.active_jobs, language)})`,
          })),
        )}
      </div>
    </aside>
  );
}
