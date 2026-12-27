# Architecture

TorobJob uses a shared job catalog, an independent crawl history and a private career workspace for each account. Django handles the catalog, validation, authentication, ingestion and REST interface. Next.js handles presentation and guest preferences. Adapters translate source formats into normalized postings, keeping the search and storage layers independent of individual job boards.

```mermaid
flowchart LR
    Browser --> Next[Next.js]
    Next -->|REST| API[Django REST API]
    API --> DB[(PostgreSQL)]
    API --> Files[(Private résumé volume)]
    API --> Redis
    Beat[Celery beat] --> Redis[(Redis broker)]
    Redis --> Worker[Celery worker]
    Worker --> Scrapy[Scrapy subprocess]
    Scrapy -->|Authorized collection| Sources[Karboom / JobVision / Jobinja / Quera]
    Scrapy --> Worker
    Worker --> DB
    Admin[Django admin] --> DB
```

## Database schema

```mermaid
erDiagram
    COMPANY ||--o{ JOB : employs
    JOB ||--o{ LISTING : has
    SOURCE ||--o{ LISTING : publishes
    SOURCE ||--o{ CRAWL_RUN : tracks
    COMPANY {
        bigint id PK
        string name
        string normalized_name UK
        string website
        text description
    }
    JOB {
        bigint id PK
        string fingerprint UK
        bigint company_id FK
        string title
        text description
        string location
        string category
        string employment_type
        string experience
        string workplace
        bigint salary_min
        bigint salary_max
        datetime published_at
        text search_text
        datetime created_at
        datetime updated_at
    }
    LISTING {
        bigint id PK
        bigint job_id FK
        bigint source_id FK
        string external_id
        string url
        datetime published_at
        datetime valid_through
        datetime last_seen_at
        boolean is_active
    }
    SOURCE {
        bigint id PK
        string slug UK
        string name
        string adapter
        json start_urls
        boolean enabled
        int delay_seconds
        int max_pages
    }
    CRAWL_RUN {
        bigint id PK
        bigint source_id FK
        string status
        datetime started_at
        datetime finished_at
        int listings_seen
        text error
    }
```

### Ingestion

1. Celery beat queues enabled sources. A manual management command can trigger the same collection task.
2. A database constraint and source-level transactional lock prevent overlapping runs for a source. Runs that exceed the task timeout are marked failed before scheduling another run.
3. Scrapy fetches permitted URLs with rate limits, extracting `JobPosting` structured data. It returns normalized input and confirmed expired URLs to the worker.
4. The normalization layer parses dates, text, employment type and explicitly denominated monthly salary. It uses Persian character and numeric normalization for identity and search.
5. Each posting is persisted transactionally. A normalized company identity and SHA-256 fingerprint of company, title, location and employment type group likely duplicate jobs. Unique `(source, external_id)` ensures repeated imports update the same listing. This heuristic may group similar vacancies or miss duplicates with inconsistent source fields. Source provenance remains available for review.
6. The catalog query includes jobs with at least one active, unexpired listing. The PostgreSQL search vector uses the `simple` dictionary and a GIN expression index. The API selects related company data and prefetches active listings to avoid per-row queries.
7. The worker updates collection status and counts. Valid-through dates and confirmed HTTP 404/410 responses deactivate listings individually.

Salaries are stored as monthly Iranian tomans. Unknown fields use explicit unknown values or null. Company profiles derive from listing metadata and optional admin enrichment. Source configuration and crawl runs are managed through Django admin.

## Career workspace schema

```mermaid
erDiagram
    USER ||--|| PROFILE : owns
    USER ||--o{ RESUME : uploads
    USER ||--o{ SAVED_JOB : bookmarks
    USER ||--o{ APPLICATION : tracks
    USER ||--o{ SAVED_SEARCH : owns
    USER ||--o{ CAREER_ALERT : receives
    SAVED_SEARCH o|--o{ CAREER_ALERT : matches
    JOB o|--o{ CAREER_ALERT : references
    APPLICATION o|--o{ CAREER_ALERT : reminds
    JOB ||--o{ SAVED_JOB : references
    JOB o|--o{ APPLICATION : catalog_reference
    RESUME o|--o{ APPLICATION : used_resume
```

Django's built-in user and database-backed session models handle authentication. The `career` app owns profile preferences, résumé metadata, bookmarks and application records. Every personal queryset is scoped to the current user. The unique user/job bookmark and application constraints make tracking and saving idempotent. Applications store title/company snapshots and an optional catalog reference, preserving their history after catalog deletion.

Private résumé files are stored under generated UUID paths outside static assets. Attachment downloads require a matching authenticated owner. Uploads are limited to PDF/DOCX signatures and size bounds, with an account quota. Deleting a résumé or account removes its file after the database transaction commits.

The recommendation service reuses the active catalog queryset and PostgreSQL full-text search. It scores explicit target-role, skill and preference matches in SQL, normalizes the score against configured weights and returns the matching reasons. The request uses same-origin Django sessions with CSRF protection, private cache headers and Redis-backed request throttles. Guest bookmarks can be imported into a user's account; locale and theme remain browser preferences.

Saved searches store validated catalog filters, an alert-enablement timestamp and a successful scan checkpoint. The periodic worker reuses the public JobFilter and active catalog queryset, scanning indexed creation timestamps in bounded batches. A short overlapping time window accounts for concurrent imports. A unique per-user notification key prevents duplicate delivery across repeated scans. Application reminders are generated once per kind, application and due date for relevant active stages. Alert snapshots preserve readable history if a job, search or application is deleted. Account deletion cascades through saved searches and notifications.

## Intelligence

The `intelligence` app stores versioned local and provider vectors in PostgreSQL with pgvector HNSW indexes, source-grounded extraction and reviewable duplicate pairs. The shared job filter supports keyword, semantic and hybrid retrieval. An account-owned analysis run records the selected jobs, optional résumé, language, consent and structured result. Celery builds evidence-based analysis, index refreshes and retention cleanup. The single OpenAI-compatible REST client validates output and meters requests, reported tokens, configured cost and latency without storing prompt bodies. The private provider flow is opt-in and keeps the original résumé file on the private volume. See [the intelligence roadmap](ai-roadmap.md) for feature and operational details.
