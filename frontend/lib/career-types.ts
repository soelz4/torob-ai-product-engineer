export type AccountUser = { id: number; email: string; full_name: string };
export type AccountSession = {
  user: AccountUser | null;
  csrf_token: string;
  saved_ids: number[];
  password_reset_enabled: boolean;
};
export type Profile = {
  full_name: string;
  headline: string;
  location: string;
  phone: string;
  portfolio_url: string;
  summary: string;
  education: string;
  work_history: string;
  skills: string[];
  target_role: string;
  preferred_location: string;
  category: string;
  experience: string;
  workplace: string;
  employment_type: string;
  salary_min: number | null;
};
export type Resume = {
  id: string;
  label: string;
  original_name: string;
  size: number;
  content_type: string;
  created_at: string;
};
export const applicationStatuses = [
  "interested",
  "applied",
  "interview",
  "offer",
  "accepted",
  "declined",
  "rejected",
  "withdrawn",
] as const;
export type ApplicationStatus = (typeof applicationStatuses)[number];
export type Application = {
  id: number;
  job_id: number | null;
  resume_id: string | null;
  title: string;
  company_name: string;
  source_url: string;
  status: ApplicationStatus;
  applied_on: string | null;
  follow_up_on: string | null;
  offer_salary: number | null;
  offer_deadline: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
};
export type Page<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type SavedSearch = {
  id: number;
  name: string;
  filters: Partial<import("./types").Filters>;
  alerts_enabled: boolean;
  created_at: string;
  updated_at: string;
  last_checked_at: string | null;
};
export type CareerAlert = {
  id: number;
  kind: "job_match" | "follow_up" | "offer_deadline";
  saved_search_id: number | null;
  job_id: number | null;
  application_id: number | null;
  title: string;
  company_name: string;
  search_name: string;
  due_on: string | null;
  created_at: string;
  read_at: string | null;
};
