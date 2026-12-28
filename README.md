# TorobJob (ترب‌جاب)

An unofficial Torob AI Product Engineer recruitment challenge project. TorobJob brings job opportunities from Iranian job boards into a unified, searchable catalog and provides a private career workspace for each user. It uses Django and PostgreSQL, a separate Next.js frontend, and a scheduled Scrapy collection pipeline.

## Quick start

Requires Docker Engine and Docker Compose v2.

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
```

| Service | Address |
| --- | --- |
| TorobJob | http://localhost:3000 |
| REST API | http://localhost:8000/api/jobs/ |
| OpenAPI UI | http://localhost:8000/api/docs/ |
| OpenAPI schema | http://localhost:8000/api/schema/ |
| Django admin | http://localhost:8000/admin/ |
| Health | http://localhost:8000/health/ |

The `migrate` service creates the database schema and configures the four sources. Fresh installations start with an empty catalog. Fictional sample jobs are available only if `SEED_DEMO=true` is explicitly configured.

Create an administrator for source management.

```bash
docker compose exec backend python manage.py createsuperuser
```

Stop services with `docker compose down`. PostgreSQL data and private résumé files persist in their respective named volumes. `docker compose logs -f backend worker beat` shows service logs.

## MVP capabilities

- Persian RTL and English interface, responsive layouts, and light/dark themes.
- Full-text search across titles, companies, descriptions, categories and locations, with Persian/Arabic character normalization and PostgreSQL GIN indexing.
- Filter by city/location, category, company, employment type, experience, workplace, salary range, publication age and source. Sort by date, relevance or salary.
- Job details, company profiles, original listing URLs and comparison of up to three jobs.
- Email/password accounts, private professional profiles, career preferences, saved jobs synced across devices, and profile-based job recommendations with match reasons.
- Private PDF/DOCX résumé uploads, downloads and deletion. Users can maintain up to five versions of up to 5 MB each.
- Application and offer tracker with stages, application and follow-up dates, offer salary and deadline, résumé association, and private notes. Track a catalog job or add an external opportunity manually.
- Saved search filters, optional in-app alerts for newly imported matches, and due-date reminders for applications and offers.
- Session authentication, CSRF protection, per-account authorization, password change, optional email recovery, account deletion, and Redis-backed throttling.
- Configurable Karboom, JobVision, Jobinja and Quera adapters, structured-data extraction, canonical job deduplication, source provenance and collection history.
- Scheduled collection every six hours and expiration checks hourly. Listings with expired deadlines are excluded from search immediately.
- AI career studio, semantic and hybrid vector search, source-grounded job insights, reviewed duplicate grouping, comparable salary estimates, résumé matching, skill gaps, optimization, interview preparation, career roadmaps and personalized comparison.
- Django admin, REST OpenAPI documentation, structured application logs, health checks and automated backend tests.

## Roadmap

| Phase | Deliverables | Status |
| --- | --- | --- |
| 1 — Foundation | Docker Compose, uv lockfile, Django/PostgreSQL models and migrations, Next.js shell | Implemented |
| 2 — Search MVP | Normalized data, full-text search, filters, details, company profiles, comparison and saved jobs | Implemented |
| 3 — Source collection | Scrapy adapter interface, source configuration, robots checks, Celery worker/beat, collection history and expiry | Implemented and verified for Karboom and Quera |
| 4 — Source onboarding | Validate public listing formats across Karboom, Quera, JobVision and Jobinja, and expand permitted coverage | In progress |
| 5 — Career workspace | Accounts, private profiles and résumés, saved jobs, explainable recommendations and application/offer tracking | Implemented |
| 6 — Alerts | Saved searches, in-app notifications, application and offer reminders | Implemented |
| 7 — Operations | Email alerts and verification, monitoring, backups, ingestion quality and production deployment | Planned |
| 8 — Intelligence | Semantic/hybrid search, job indexing/extraction, matching, skill gaps, comparison, salary estimates, résumé optimization, interview preparation and career roadmap | Implemented with local fallback and optional provider |

The intelligence tools work with the local fallback without an API key. See the [intelligence roadmap and configuration](docs/ai-roadmap.md) for all twelve features, the provider settings, evidence/privacy behavior and monitoring.

## Personal career workspace

Browse and compare jobs as a guest. Create an account with an email address and password to use the personal workspace. Existing guest bookmarks are imported into your account when you sign in. Browser-local theme and language preferences continue to work.

Complete your profile with your professional background, skills, target role, preferred location, category, experience, employment type, workplace and salary expectation. The **For you** view ranks active jobs in PostgreSQL using explicit matches against these preferences. The percentage is the proportion of your configured preference weights that match a listing, and each card displays the matching factors. This is a deterministic ranking, and unknown job attributes do not receive matching credit.

Upload résumé versions in **My profile**. Files live in a private Docker volume and can be retrieved through owner-authorized attachment downloads. Applying for a job takes place on its original board. Use **Track application** to create a private record, or add an external opportunity manually in **Applications**. Move through the interested, applied, interview, offer, accepted, declined, rejected and withdrawn stages. Record offer compensation, decision deadlines, follow-ups, the résumé used, and notes. Tracked records retain their job and company names if the original listing disappears.

The account page supports password changes and password-confirmed account deletion, which removes the user's profile, résumé files, bookmarks and tracking records. Email recovery becomes available when `PUBLIC_APP_URL`, `EMAIL_HOST` and the SMTP settings are configured.

## Source collection

The four boards are configured and disabled on a fresh installation. Source availability and authorization are managed per deployment.

| Board | Public start URL | Integration |
| --- | --- | --- |
| Karboom | [Jobs](https://karboom.io/jobs) and configured category pages | Public JobPosting JSON-LD and six-character listing IDs verified. [Robots](https://karboom.io/robots.txt) · [Terms](https://karboom.io/terms-and-conditions) |
| Quera | [Careers sitemap](https://quera.org/sitemap_careers.xml) | Public Magnet JobPosting JSON-LD and five-character listing IDs verified. [Robots](https://quera.org/robots.txt) · [Terms](https://quera.org/terms) |
| JobVision | [Job sitemap](https://jobvision.ir/sitemap.xml) | Public JobPosting JSON-LD format verified. Its [terms](https://jobvision.ir/terms) restrict extraction and redistribution. Obtain approval for the intended usage. |
| Jobinja | [Job index](https://jobinja.ir/jobs) | HTTP 403 for the public job index and robots.txt in this environment. Live format unverified. |

Open **Sources** in Django admin, configure permitted start URLs and enable sources for authorized personal collection. Before wider distribution, verify the respective data reuse permissions. Configure a meaningful `CRAWLER_USER_AGENT` with a contact address, a delay at or above the source's rate limit, and a bounded `max_pages` (default 50). Source names and settings are stored in PostgreSQL.

```bash
# Run one enabled source synchronously and inspect its CrawlRun in admin.
docker compose exec backend python manage.py collect_jobs jobvision
docker compose exec backend python manage.py collect_jobs jobinja
docker compose exec backend python manage.py collect_jobs karboom
docker compose exec backend python manage.py collect_jobs quera

# Queue enabled sources via Celery.
docker compose exec backend python manage.py shell -c 'from jobs.tasks import schedule_collection; schedule_collection.delay()'
```

The worker checks robots.txt before collection, enforces a single concurrent request with a delay, restricts requests to the configured public HTTPS hostname, limits the number of pages, and stops on HTTP 403/429. Scrapy also applies its own robots rules. It extracts schema.org JobPosting JSON-LD from public listing URLs and discovers relevant links from a sitemap or HTML index. It does not use private endpoints or authentication. Recent sitemap entries are prioritized and known active listing URLs are revisited periodically. Missing structured data is recorded in the crawl history.

A listing expires when a published `validThrough` has passed or its directly checked URL returns 404/410. An interrupted or partial crawl does not expire missing listings. Source-specific salary values without an explicit monthly IRR amount, missing experience fields and other ambiguous data are represented as unknown. Explicit experience levels are normalized, and structured months-of-experience values are grouped into entry (under two years), mid (two to under five years) and senior (five years or more). Source records can be disabled independently.

There is no source-specific live extraction guarantee until authorized end-to-end runs are verified. Extend the adapter registry in `backend/collector/adapters.py` for additional source formats or permitted feeds. The pipeline uses a subprocess for Scrapy so Celery can safely schedule repeated crawls without restarting a Twisted reactor in the worker.

An initial local collection with a 20-page budget per board completed successfully for Karboom (16 active listings) and Quera (19 active listings). JobVision and Jobinja remain disabled pending permitted access. Live listings reside in the local PostgreSQL volume.

To remove any fictional sample data from an older installation, set `SEED_DEMO=false` and run `docker compose exec backend python manage.py purge_demo`. This removes demo listings, their orphaned jobs and companies, and the Demo source, while preserving records with live provenance.

## Architecture and schema

See [architecture and database schema](docs/architecture.md) for responsibilities, relationships and ingestion flow.

Frontend design decisions are documented in the [TorobJob design system](frontend/design-system/torobjob/MASTER.md), including the bilingual typography, responsive navigation and accessible account workflows.

```text
.
├── backend/
│   ├── config/                  Django settings, URLs and Celery configuration
│   ├── collector/               Scrapy runner and configurable source adapters
│   ├── jobs/                    Models, API, filters, normalization and tasks
│   │   ├── management/commands/  Source setup and manual collection
│   │   └── migrations/          Versioned schema
│   ├── career/                  Accounts, profiles, résumés, bookmarks, recommendations and applications
│   ├── intelligence/            Provider client, vector indexes, evidence-based analyses and tasks
│   ├── pyproject.toml
│   ├── uv.lock
│   └── Dockerfile
├── frontend/
│   ├── app/                     Next.js App Router and global theme
│   ├── components/              Job cards, filters, details and comparison
│   ├── lib/                     Types, translations, persistent preferences
│   ├── package-lock.json
│   └── Dockerfile
├── docker/postgres/             PostgreSQL 18 Alpine with pgvector
├── docs/architecture.md
├── docs/ai-roadmap.md
├── compose.yaml
└── .env.example
```

The browser communicates with the Next.js origin under `/api/`. A Next.js rewrite proxies requests to Django inside the Compose network. Django remains the source of truth for jobs and authenticated user data. PostgreSQL stores the catalog, sessions, profiles, bookmarks and application records. The private media volume stores résumé file contents. Redis brokers background tasks and backs authentication/upload throttles. Celery worker performs scheduled collection, and Celery beat publishes scheduled tasks. Guest bookmarks, theme and language are browser-local.

## API examples

```bash
curl 'http://localhost:8000/api/jobs/?q=python&employment_type=full_time&ordering=relevance'
curl 'http://localhost:8000/api/jobs/?salary_min=40000000&days=7&source=quera'
curl 'http://localhost:8000/api/jobs/facets/'
curl 'http://localhost:8000/api/companies/'
```

`GET /api/jobs/{id}/` returns an active job and its active source links. `GET /api/companies/{id}/` returns a company profile and active job count. The list endpoints use page-number pagination (`page`, `page_size`, maximum 50), with relative pagination links usable through either API origin. Salary values use monthly Iranian tomans. The salary filter finds ranges that overlap the requested bounds, with unknown salaries excluded when a salary filter is applied. `ids` accepts up to 50 comma-separated job IDs for shortlists and comparison.

The account and career endpoints are documented in OpenAPI. Start with `GET /api/account/session/` to obtain the CSRF token and session state. Register/login with `POST /api/account/register/` or `POST /api/account/login/`, preserving the session cookie and using the latest `X-CSRFToken` header for writes. Authenticated endpoints under `/api/career/` provide profile GET/PATCH, résumé list/upload/download/delete, saved jobs, recommendations, and application CRUD/stats. Personal responses are marked private and non-cacheable.

Save the current search from Explore. Each account can store up to 20 named searches, replay their filters and enable or mute matching-job alerts. The notification bell shows unread alerts. Celery checks new canonical jobs and due application/offer dates every 15 minutes. A newly enabled search starts from the time it is enabled. Previously imported jobs remain available through the saved search itself. Reminders use Tehran dates and arrive once per application and due date. Notifications are stored in the account inbox.

The saved-search API is available at `/api/career/searches/` (CRUD). `/api/career/alerts/` lists account notifications, `?read_at__isnull=true` filters unread items, and `GET /api/career/alerts/unread-count/` returns their count. `POST /api/career/alerts/{id}/read/` and `POST /api/career/alerts/read-all/` mark notifications as read.

## AI provider setup

The default example uses AvalAI with GPT-5 Nano (minimal reasoning) and `text-embedding-3-small`. Set `AI_API_KEY` in the ignored `.env` file to your AvalAI key. Both key fields are intentionally empty in `.env.example`, so local tools work on a fresh setup. Other OpenAI-compatible providers can use the same provider/model settings. For local services use the reachable `/v1` endpoint. Recreate services with `docker compose up -d`; the worker will enrich the catalog incrementally. Private model sharing is disabled by default and requires server configuration and user consent.

See [AI configuration, APIs and architecture](docs/ai-roadmap.md) for complete instructions, pgvector deployment, cost monitoring and limitations.

## Local development

Backend requires Python 3.12 and [uv](https://docs.astral.sh/uv/). uv creates and uses `backend/.venv`, and Docker uses the same locked dependency set. To work with a local PostgreSQL instance that has the pgvector extension installed and a Redis instance, set `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `REDIS_URL` as needed.

```bash
cd backend
uv sync --locked
source .venv/bin/activate
python manage.py migrate
python manage.py seed_demo --sources-only
python manage.py runserver
```

Frontend requires Node.js 24 LTS (also used in its Docker image).

```bash
cd frontend
npm ci
npm run dev
```

The development frontend defaults to `http://localhost:8000`. Set `BACKEND_URL` before starting Next.js if your API runs elsewhere. Next.js bakes the proxy destination into its production build. Set the Docker build argument in Compose when deploying against a different network topology.

## Verification

```bash
docker compose exec backend python manage.py check
docker compose exec backend python manage.py test
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py spectacular --validate --file /tmp/openapi.yaml

cd backend
uv run ruff check .
uv run ruff format --check .

cd ../frontend
npm run lint
npm run typecheck
npm run build
```

The backend tests use PostgreSQL to verify the catalog, deduplication, source collection and expiry, authentication and CSRF, password recovery, account isolation, private uploads/deletion, bookmarks, recommendations and application tracking. Tests do not make real source requests or send real email.

## Deployment configuration

The Compose configuration supports local development over HTTP and a public deployment behind an HTTPS reverse proxy. Before opening registration to the internet, set unique strong secrets, configure allowed hosts and trusted origins, set `DJANGO_SECURE_COOKIES=true`, and enable `DJANGO_SECURE_SSL_REDIRECT` and HSTS as appropriate. Set `DJANGO_TRUST_PROXY=true` only behind a trusted reverse proxy that sets the HTTPS forwarding header. Limit public request size and authentication traffic at the proxy, configure SMTP for recovery, scan uploads in an isolated environment, and back up both PostgreSQL and the private media volume. Review source redistribution permissions for public catalog access. Database and Redis ports are internal to Docker by default. Application processes run as non-root users. The backend uses Gunicorn and WhiteNoise; the frontend serves a standalone production build. Use `FRONTEND_PORT` and `BACKEND_PORT` to change published local ports.

## License and affiliation

Unofficial personal recruitment challenge project. Torob, Karboom, JobVision, Jobinja and Quera names belong to their respective owners. Source data rights remain with their respective owners.
