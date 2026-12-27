import type { Language } from "./types";

export const features = [
  "match",
  "gap",
  "optimize",
  "interview",
  "roadmap",
  "comparison",
] as const;
export type Feature = (typeof features)[number];
export type AIStatus = {
  chat_configured: boolean;
  embeddings_configured: boolean;
  private_provider_allowed: boolean;
  private_ranking_allowed: boolean;
  indexed_jobs: number;
  model_indexed_jobs: number;
};
export type SkillEvidence = { name: string; evidence: string };
export type JobInsight = {
  mode: "local" | "model";
  skills: SkillEvidence[];
  summary: string[];
  responsibilities: string[];
  salary_estimate: {
    sample_count: number;
    minimum: number | null;
    median: number | null;
    maximum: number | null;
    cohort: string;
    currency: "IRT";
  };
  duplicates: {
    job_id: number;
    title: string;
    status: "pending" | "confirmed";
    similarity: number;
    method: "concept" | "model";
  }[];
};
export type AnalysisResult = {
  mode: "local" | "model";
  resume_state: "none" | "read" | "unreadable";
  matched: number | null;
  total: number | null;
  score: number | null;
  relevance?: {
    job_id: number;
    title: string;
    score: number;
    mode: "local" | "model";
  }[];
  sections: {
    title: string;
    items: {
      title: string;
      detail: string;
      evidence: string[];
      job_id: number | null;
    }[];
  }[];
  jobs: { id: number; title: string }[];
};
export type AnalysisRun = {
  id: string;
  feature: Feature;
  language: Language;
  job_ids: number[];
  resume_id: string | null;
  use_provider: boolean;
  status: "pending" | "running" | "complete" | "failed";
  result: AnalysisResult | Record<string, never>;
  created_at: string;
  updated_at: string;
};
