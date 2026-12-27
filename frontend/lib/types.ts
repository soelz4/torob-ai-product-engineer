export type Language = "fa" | "en";
export type Company = {
  id: number;
  name: string;
  website: string;
  description: string;
  active_jobs?: number;
};
export type Listing = {
  source: string;
  source_name: string;
  url: string;
  published_at: string | null;
  valid_through: string | null;
};
export type Job = {
  id: number;
  title: string;
  company: Company;
  description: string;
  location: string;
  category: string;
  employment_type: string;
  experience: string;
  workplace: string;
  salary_min: number | null;
  salary_max: number | null;
  published_at: string | null;
  listings: Listing[];
  match_score?: number;
  match_reasons?: string[];
  semantic_score?: number;
  ranking_score?: number;
  ranking_mode?: "local" | "model";
};
export type Option = { value: string | number; label: string };
export type SourceOption = Option & { enabled: boolean; active_jobs: number };
export type Facets = {
  locations: string[];
  categories: string[];
  sources: SourceOption[];
  companies: Option[];
  total: number;
};
export type JobPage = {
  count: number;
  next: string | null;
  previous: string | null;
  results: Job[];
};
export type Filters = {
  q: string;
  mode: string;
  location: string;
  category: string;
  employment_type: string;
  experience: string;
  workplace: string;
  salary_min: string;
  salary_max: string;
  company: string;
  days: string;
  source: string;
  ordering: string;
};
export const emptyFilters: Filters = {
  q: "",
  mode: "keyword",
  location: "",
  category: "",
  employment_type: "",
  experience: "",
  workplace: "",
  salary_min: "",
  salary_max: "",
  company: "",
  days: "",
  source: "",
  ordering: "newest",
};
