# Architecture

TorobKar uses a four-model catalog and an independent crawl history. Django handles the catalog, validation, ingestion and REST interface. Next.js handles presentation and guest preferences. Adapters translate source formats into normalized postings, keeping the search and storage layers independent of individual job boards.

```mermaid
flowchart LR
    Browser --> Next[Next.js]
    Next -->|REST| API[Django REST API]
    API --> DB[(PostgreSQL)]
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

Salaries are stored as monthly Iranian tomans. Unknown fields use explicit unknown values or null. Company profiles derive from listing metadata and optional admin enrichment. Source configuration and crawl runs are managed through Django admin. Guest saved jobs, theme, and locale are browser-local MVP preferences. Account-scoped preferences and source-specific metadata can be added in later migrations.
