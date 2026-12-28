# TorobJob intelligence roadmap

The existing catalog, account, profile, résumé, application and saved-search APIs remain the foundation. The intelligence app adds read-only enrichment and account-owned analysis runs. Model access is optional and disabled until configured.

| Stage | Features | Implementation |
| --- | --- | --- |
| 1. Foundation | Provider configuration, privacy, structured output validation, token/cost/latency monitoring | OpenAI-compatible REST client, separate model and embedding settings, daily request cap, Redis cache, usage records, PostgreSQL pgvector |
| 2. Catalog intelligence | Semantic and hybrid search, structured extraction, job summaries, duplicate detection | Indexed job content, multilingual concept fallback, model embeddings and evidence selection, reviewable duplicate pairs |
| 3. Decision support | Personalized ranking, résumé matching, skill gaps, intelligent comparison, salary estimation | Evidence-based scoring, observed salary cohorts, account-owned analysis jobs |
| 4. Career tools | Résumé optimization, interview preparation, career roadmap | Private résumé text extraction, localized evidence-grounded guidance, model-assisted prioritization |
| 5. Experience and delivery | Bilingual UI, persistent layout, smooth transitions, tests, Docker deployment | Integrate features into Explore, For you, job details, comparison and the Career Studio |

## Design principles

Job facts come from the original listing or canonical catalog. Extraction and summarization may select verified source excerpts. Salary estimates use disclosed peer salaries with sample counts. Duplicate candidates need human review before grouping. Candidate evidence comes from explicit profile fields and selected résumé excerpts, and gaps mean missing evidence. Guidance is actionable and does not invent experience, qualifications, pay, interview questions asked by a specific employer, or guaranteed outcomes.

The local fallback uses deterministic bilingual concept matching and structured templates. A configured provider can generate embeddings, propose evidence-grounded extractions and prioritize guidance. Model output is constrained and checked before it is displayed. Private profile or résumé excerpts are processed locally by default. Per-run opt-in and server configuration are required before any minimized private context is sent to a provider.

## Provider configuration

The server reads `.env` through Docker Compose. With an empty API key, the local feature-hashed multilingual concept vectors and evidence-based career tools work immediately. The local vectors are lexical/concept representations, with a limited Persian/English synonym dictionary. A configured embedding model provides broader semantic retrieval. Existing keyword search continues to work independently.

For OpenAI-compatible cloud access, set `AI_API_KEY` (or `OPENAI_API_KEY` for direct OpenAI), `AI_BASE_URL`, `AI_PROVIDER`, `AI_CHAT_MODEL` and `AI_EMBEDDING_MODEL`. Keys are server-side environment variables and must not be committed or placed in frontend configuration. Prices are optional operator-supplied USD rates per million tokens; blank prices and missing usage remain unknown. `AI_DAILY_REQUEST_LIMIT` is a shared daily request cap; it is not a dollar cap. The remote catalog worker runs in small batches, and public semantic searches have a short deadline and a one-day query-vector cache. Prioritize a paid-provider budget appropriate for the deployment.

### AvalAI economy configuration

The example configuration uses `https://api.avalai.ir/v1`, `gpt-5-nano` with `max_completion_tokens` and `AI_CHAT_REASONING_EFFORT=minimal`, and `text-embedding-3-small` with 1536 dimensions. Enter the AvalAI credential in `AI_API_KEY` in the ignored `.env` file. The model catalog reported USD 0.05 input and 0.40 output per million GPT-5 Nano tokens, and USD 0.02 per million embedding tokens on December 28, 2026. Verify current rates when changing models. [AvalAI GPT-5 Nano](https://docs.avalai.org/en/models/gpt-5-nano) and [AvalAI API reference](https://docs.avalai.org/en/api-reference/introduction).

The Basic tier permits one GPT-5 Nano request and three embedding requests per minute. Shared Redis intervals of 61 and 21 seconds protect that tier across backend and Celery workers. Catalog enrichment processes one job per five-minute scan, with a 250-request daily cap and local fallback when a slot is unavailable. Adjust these settings if your account tier changes. Hybrid search continues using local concept vectors for jobs that have not yet been enriched. Private model use is opt-in per analysis or ranking session when `AI_ALLOW_PRIVATE_DATA=true`.

For a local OpenAI-compatible service such as Ollama, LM Studio or vLLM, configure its `/v1` base URL reachable from `backend` and `worker`. Docker maps `host.docker.internal` to the host gateway. For example:

```dotenv
AI_ENABLED=true
AI_PROVIDER=local
AI_BASE_URL=http://host.docker.internal:11434/v1
AI_API_KEY=
OPENAI_API_KEY=
AI_ALLOW_KEYLESS=true
AI_CHAT_MODEL=your-installed-chat-model
AI_EMBEDDING_MODEL=your-installed-multilingual-embedding-model
AI_EMBEDDING_DIMENSIONS=768
AI_SEND_EMBEDDING_DIMENSIONS=false
AI_RESPONSE_FORMAT=json
AI_CHAT_TOKEN_PARAMETER=max_tokens
AI_CHAT_REASONING_EFFORT=
AI_CHAT_MIN_INTERVAL_SECONDS=0
AI_EMBEDDING_MIN_INTERVAL_SECONDS=0
```

Replace model names and the embedding dimension with those of the running service. The fixed pgvector storage size is 1536; smaller model vectors are zero-padded without changing their cosine geometry. Models with more dimensions must support requesting a smaller vector. `AI_RESPONSE_FORMAT=schema` requests strict JSON Schema, `json` requests JSON object mode, and `prompt` requests JSON through the prompt for compatible servers without a response-format parameter. All responses are validated locally, including evidence references and action indices. `AI_CHAT_TOKEN_PARAMETER=max_completion_tokens` supports models that require this parameter instead of `max_tokens`. Use an HTTPS URL for a remote provider and trusted private networking for a local HTTP provider.

After editing `.env`, recreate the services with `docker compose up -d`. The index task scans every five minutes and refreshes vectors when job content or model configuration changes. `docker compose exec backend python manage.py index_jobs --all` indexes all active jobs locally immediately. To trigger optional enrichment, run `docker compose exec backend python manage.py shell -c 'from intelligence.tasks import refresh_models; refresh_models.delay()'`. The provider is contacted only when enabled and configured. No external model is bundled or downloaded automatically.

## Request and data flow

- `GET /api/jobs/?q=...&mode=hybrid&ordering=relevance` applies ordinary filters before bounded pgvector nearest-neighbor selection, then combines cosine similarity with PostgreSQL full-text ranking. `semantic` emphasizes vector relevance. Keyword search remains the default. Saved-search alerts run local concept matching so personal saved queries are not submitted to a provider in the background.
- `GET /api/ai/jobs/{id}/` returns extractive summary, mentioned skills and their exact source excerpts, observed salary estimate, and related-vacancy candidates. Catalog enrichment can select evidence through structured model output. Canonical salary, location, employment and other fields remain in the job API.
- `GET /api/career/recommendations/?smart=true` ranks explicit preferences (75%) and local text relevance (25%) when text evidence exists. The existing profile match percentage remains explicit preference coverage. An authenticated, CSRF-protected `POST /api/career/recommendations/` with `{"use_provider":true}` optionally embeds only the redacted target role and listed skills if private provider access is enabled. Missing or unavailable model vectors use local relevance.
- `POST /api/ai/analyses/` accepts a feature (`match`, `gap`, `optimize`, `interview`, `roadmap`, `comparison`), `language` (`fa`/`en`), selected `job_ids`, optional owner-only `resume_id` and explicit `use_provider` consent. It queues an account-owned Celery run. `GET /api/ai/analyses/{id}/` polls status and results; `GET /api/ai/analyses/` lists recent runs; `DELETE /api/ai/analyses/{id}/` deletes the run. Equivalent requests reuse a recent result; a provider fallback can be retried after a short cooldown. Résumé analysis reads text from PDF/DOCX on the worker's read-only private volume, with page/text bounds. Image-only or encrypted PDFs fall back to profile evidence; OCR is outside this release.
- `GET /api/ai/status/` reports capability availability and indexed counts. Staff-only `GET /api/ai/usage/` and Django admin report request counts, actual reported input/output tokens, estimated USD cost when priced, latency and errors. Usage metadata retains 30 days; account analyses retain seven days and can be deleted sooner. Provider requests and application access logs omit raw prompts and résumé files.

### Evidence and privacy

Résumé matches measure explicit skill mentions and supporting excerpts, with text similarity displayed separately. They do not measure verified proficiency or hiring probability. Missing skill evidence may be filled by real experience or learned; suggested résumé edits never add invented experience, credentials, dates, or metrics. Interview prompts are hypothetical practice. The career roadmap uses skills from selected or relevant actual listings. The model may order prevalidated guidance and extract source-grounded skills, but cannot add free-form factual claims to the displayed results.

Job summaries and extracted source evidence preserve the listing language; UI labels and guidance support Persian and English. Salary estimates require at least five comparable active jobs with both salary bounds disclosed. The median and interquartile range use observed salary range midpoints, excluding the target listing. The cohort starts with category, location and known employment/experience criteria and broadens to category/location when necessary. Estimates are labeled separately from disclosed salaries.

Exact fingerprint deduplication remains transactional. Concept/model similarity proposes same-company, compatible-location/employment candidate pairs. Review them in Django admin under Duplicate candidates. Marking a pair confirmed groups the secondary listing in catalog search only if its primary listing also matches the current filters. Both original jobs, links, direct detail URLs, saved jobs and applications remain accessible. Dismissal reverses grouping. Source-specific filters and ID-based comparisons preserve independent listings.

Cloud sharing of private context requires `AI_ALLOW_PRIVATE_DATA=true` on the server and explicit opt-in for each analysis or ranking session. Names, obvious contact data, URLs and phone numbers are redacted; only bounded relevant text is submitted. Files, passwords, account identifiers and raw private prompts are never transmitted or logged. Analysis rows use per-user authorization and cascade on account or selected résumé deletion. Remote search can submit the search phrase to the configured embedding service only when semantic/hybrid mode is selected. Local-only processing is available for all career tools. Review the provider's own retention policy before enabling private sharing.

## Deployment and verification

The PostgreSQL 18 Alpine image is extended in `docker/postgres/Dockerfile` with pgvector built from a pinned release. This preserves the existing image's PostgreSQL major version and Alpine cluster format. The existing `postgres_data` and `private_media` volumes are reused. The Django migration creates the vector extension, tables and HNSW indexes. On existing installations back up the database before replacing the image. Never remove the data volumes to enable pgvector.

```bash
docker compose up --build -d
docker compose exec backend python manage.py index_jobs --all
docker compose exec backend python manage.py test
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py spectacular --validate --file /tmp/openapi.yaml
cd frontend
npm run lint && npm run typecheck && npm run build
```

Provider contract references: [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat), [embedding API](https://developers.openai.com/api/reference/resources/embeddings/methods/create), [pgvector](https://github.com/pgvector/pgvector). The tests exercise real PostgreSQL/vector operations and mock external model calls without a key.
