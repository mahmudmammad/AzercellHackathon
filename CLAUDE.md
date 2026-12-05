# CLAUDE.md — Panopticon: Mobile App Security Scanner

## Project overview

Panopticon is a hackathon project (track A1: Mobile Application and Endpoint Security).
It scans an uploaded Android APK, finds security problems, maps them to OWASP MASVS,
explains them in plain language, and suggests Kotlin fixes.

Pitch: **Scan → Fix → Protect**
- **Scan**: static analysis of an APK (required minimum result)
- **Fix**: AI explanations, false-positive filtering, Kotlin fix snippets
- **Guard**: a GitHub Action that fails a build on critical findings
- **Protect** (stretch): a Kotlin runtime protection library

The demo must work end to end: a judge uploads a real APK and sees a scored report within ~1 minute.
Reliability of the demo matters more than the number of features.

## Priorities (build in this order)

1. **MVP (must ship)**: upload APK → decompile → rules → MASVS-scored report in the web UI
2. AI explanation layer for findings
3. PDF/HTML report export
4. GitHub Action / CLI mode for CI
5. Stretch: Kotlin protection SDK (`protect/`), dynamic analysis with Frida

Never start a later step while an earlier one is broken.

## Tech stack

- **Backend**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn
- **Decompilers**: `apktool` (manifest + resources), `jadx` (Java/Kotlin source), run inside Docker
- **Analysis**: Python rules engine; rules defined in YAML
- **Job handling**: FastAPI background tasks + SQLite (keep it simple, no Celery/Redis unless needed)
- **LLM**: Anthropic API (Claude), called from `backend/app/ai/`
- **Frontend**: React + Vite + TypeScript + Tailwind; Recharts for the MASVS radar chart
- **Reports**: Jinja2 HTML templates; WeasyPrint for PDF
- **Container**: Docker + docker-compose (one command starts everything)
- **Protect SDK (stretch)**: Kotlin, Android library module, Jetpack Compose helpers

## Repository layout

```
panopticon/
├── CLAUDE.md
├── docker-compose.yml
├── backend/
│   ├── Dockerfile               # includes JDK, apktool, jadx
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py              # FastAPI app, routes
│   │   ├── api/                 # route handlers (upload, scan status, report)
│   │   ├── core/                # config, logging, paths
│   │   ├── decompile/           # apktool + jadx wrappers
│   │   ├── analyzers/           # one module per area (manifest, secrets, storage, network, crypto)
│   │   ├── rules/               # YAML rule files + loader
│   │   ├── scoring/             # MASVS category scores
│   │   ├── ai/                  # LLM explanation + false-positive triage
│   │   ├── report/              # Jinja2 templates, PDF export
│   │   ├── models.py            # Pydantic models (Finding, ScanResult, ...)
│   │   └── db.py                # SQLite access
│   ├── cli.py                   # `panopticon scan app.apk --fail-on high`
│   └── tests/
│       ├── fixtures/            # small test APKs + decompiled snippets
│       └── ...
├── frontend/
│   └── src/
│       ├── pages/               # Upload, ScanProgress, Report
│       ├── components/          # FindingCard, RadarChart, CodeSnippet, SeverityBadge
│       └── api/                 # typed API client
├── action/                      # GitHub Action (action.yml + entrypoint)
├── protect/                     # (stretch) Kotlin Android library
└── samples/                     # InsecureBankv2.apk, DIVA.apk (gitignored, download script)
```

## Scan pipeline

1. `POST /api/scans` — accept APK (max 150 MB), compute SHA-256, store in `data/uploads/<sha>.apk`
2. If a scan for the same SHA-256 exists, return the cached result (important for demo speed)
3. Decompile in parallel:
    - `apktool d -f -o <out>/apktool <apk>`
    - `jadx -d <out>/jadx --no-res --show-bad-code <apk>`
    - Timeout each tool at 120 s; continue with partial output if one fails
4. Run all analyzers; each returns `list[Finding]`
5. Deduplicate findings (same rule + same file + same line)
6. Compute MASVS scores
7. AI layer enriches findings (async; the report is usable before AI finishes)
8. `GET /api/scans/{id}` returns status + result; frontend polls every 1 s

## Finding model

```python
class Finding(BaseModel):
    id: str
    rule_id: str                 # e.g. "SECRET_AWS_KEY"
    title: str
    severity: Literal["critical", "high", "medium", "low", "info"]
    masvs: str                   # e.g. "MASVS-STORAGE-1"
    mastg_ref: str | None        # MASTG test ID when available
    file: str | None             # relative path in decompiled output
    line: int | None
    snippet: str | None          # max ~10 lines around the match
    evidence: str | None         # the matched value, MASKED for secrets
    description: str
    recommendation: str
    fix_kotlin: str | None       # filled by rules or AI
    ai_explanation: str | None
    ai_false_positive: bool | None
    confidence: Literal["high", "medium", "low"]
```

## Analyzers (MVP checks)

**Manifest (`MASVS-PLATFORM`, `MASVS-RESILIENCE`)**
- `android:debuggable="true"`
- `android:allowBackup="true"` without backup rules
- Exported activities/services/receivers/providers without a permission
- `usesCleartextTraffic="true"`
- Dangerous permissions; flag permissions never referenced in code (over-privileged)
- `minSdkVersion` below 23

**Secrets (`MASVS-STORAGE`, `MASVS-CRYPTO`)**
- Regex rules: AWS keys, Google API keys (`AIza...`), Firebase URLs, Slack/Stripe/GitHub tokens, JWTs, PEM private keys, generic `password=`/`secret=`/`api_key=` assignments
- Shannon-entropy check for long random strings in `strings.xml` and string constants
- Ignore known false positives: Android resource IDs, test fixtures, library packages (`androidx/`, `com/google/android/`, `kotlin/`)

**Local storage (`MASVS-STORAGE`)**
- `SharedPreferences` writes whose key contains token/password/secret/pin
- `MODE_WORLD_READABLE` / `MODE_WORLD_WRITEABLE`
- `getExternalStorageDirectory`, writes to external storage
- SQLite usage without SQLCipher
- Sensitive data in `Log.d/v/i`

**Network (`MASVS-NETWORK`)**
- Custom `X509TrustManager` with an empty `checkServerTrusted`
- `HostnameVerifier` that always returns `true`
- `http://` URLs in code and resources
- Missing or permissive `network_security_config.xml` (cleartext allowed, user CAs trusted)
- No certificate pinning (info-level)

**Crypto (`MASVS-CRYPTO`)**
- `AES/ECB`, `DES`, `RC4`, `MD5`, `SHA1` for security purposes
- Hardcoded keys/IVs passed to `SecretKeySpec` / `IvParameterSpec`
- `java.util.Random` used for security values

**Code / resilience (`MASVS-CODE`, `MASVS-RESILIENCE`)**
- WebView with `setJavaScriptEnabled(true)` + `addJavascriptInterface`
- WebView `setAllowFileAccess(true)`
- No root/tamper detection found (info-level; links to the Protect SDK)

## Rules format

Rules live in `backend/app/rules/*.yaml`. Adding a regex check must not require Python changes.

```yaml
- id: SECRET_GOOGLE_API_KEY
  title: Hardcoded Google API key
  severity: high
  masvs: MASVS-STORAGE-1
  mastg: MASTG-TEST-0012
  target: [java, xml]            # java = jadx output, xml = apktool resources/manifest
  pattern: 'AIza[0-9A-Za-z\-_]{35}'
  exclude_paths: ['androidx/', 'com/google/android/gms/']
  description: >
    A Google API key is embedded in the app and can be extracted by anyone.
  recommendation: >
    Restrict the key in Google Cloud Console (package name + SHA-1) or move calls to your backend.
  fix_kotlin: |
    // Load from BuildConfig injected at build time, and restrict the key server-side
    val apiKey = BuildConfig.MAPS_API_KEY
```

Complex checks (unused permissions, entropy, data flow) are Python analyzers instead.

## Scoring

- Each MASVS category starts at 100
- Deduct: critical 40, high 20, medium 10, low 3, info 0
- Findings the AI marks as false positive with high confidence do not deduct
- Floor at 0; overall score = average of categories
- Severity caps: any critical finding caps the overall score at 39 (F); any high finding caps it at 59 (D).
  A clean category must not hide a serious issue. The report shows the reason (`cap_reason`).
- Grade: A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40, F < 40
- Scoring logic lives only in `scoring/`; keep it deterministic and unit-tested

## AI layer

- Model: read from `ANTHROPIC_MODEL` env var; API key from `ANTHROPIC_API_KEY`
- Batch findings (up to ~15 per request) to save time and cost
- For each finding, return JSON: `{id, explanation, false_positive, confidence, fix_kotlin}`
- Explanations: 2–4 sentences, plain language, for an Android developer who is not a security expert
- Fixes: idiomatic Kotlin (Keystore, EncryptedSharedPreferences/DataStore, OkHttp `CertificatePinner`, `FLAG_SECURE`)
- **Never send full secret values to the LLM**: mask everything except the first 4 and last 4 characters
- Send only the snippet around a finding, never whole files
- If the API fails or times out, the report still works without AI fields; show "AI unavailable"
- Validate LLM JSON with Pydantic; drop malformed items instead of crashing

## Frontend

- **Upload page**: drag-and-drop APK, buttons for the bundled sample apps (one-click demo)
- **Progress page**: live steps (Decompiling → Analyzing → Scoring → AI review)
- **Report page**:
    - Overall grade + score, app name, package, version, SHA-256
    - MASVS radar chart
    - Findings grouped by category, sorted by severity, with filter chips
    - Each finding card: severity badge, MASVS tag, code snippet with highlighted line, AI explanation, Kotlin fix with copy button
    - Export buttons: PDF, HTML, JSON
- Clean, dark security-dashboard look; must be readable on a projector (large fonts, high contrast)

## CLI and GitHub Action

```
python -m cli scan app.apk --format json --out report.json --fail-on high
```
- Exit code 1 when any finding is at or above `--fail-on` severity (excluding AI false positives)
- `action/action.yml` runs the Docker image on the built APK and uploads the HTML report as an artifact
- Optional `.panopticon-ignore.yaml` to suppress findings by rule ID or path

## Security of the scanner itself

APKs are untrusted input.
- Never execute anything from an APK; only decompile and read
- Decompile in a temp dir per scan; reject zip entries with `..` or absolute paths
- Limits: 150 MB upload, 120 s per tool, cap number of files scanned and file size read
- Run decompilers as a non-root user in the container
- Mask secrets in the UI, reports, logs and LLM prompts
- Delete uploads and decompiled output after 24 h (except demo samples)

## Commands

```bash
docker compose up --build                       # full stack: http://localhost:5173
cd backend && uvicorn app.main:app --reload     # backend only
cd backend && pytest -q                          # tests
cd backend && ruff check . && ruff format .     # lint/format
cd backend && mypy app                           # types
cd frontend && npm run dev                       # frontend only
cd frontend && npm run lint && npm run build
./scripts/fetch_samples.sh                       # download InsecureBankv2, DIVA, OVAA, AndroGoat, InjuredAndroid
./scripts/benchmark.sh                           # detection benchmark (recall vs. hand-verified bugs)
```

## Coding conventions

**Python**
- Type hints everywhere; Pydantic models for all data crossing module boundaries
- Each analyzer is a class with `name` and `run(ctx: ScanContext) -> list[Finding]`; register it in `analyzers/__init__.py`
- No global state; pass `ScanContext` (paths, manifest, config)
- `subprocess.run` with argument lists only, never `shell=True`
- Use `logging`, not `print`

**TypeScript**
- Strict mode; API types mirror the Pydantic models
- Function components + hooks; no global state library unless needed

**Kotlin (protect/)**
- Kotlin + Compose; public API small and documented with KDoc
- No reflection tricks that break with R8; include consumer ProGuard rules

## Testing

- Unit test every rule with a positive and a negative fixture snippet
- Snapshot test: scanning InsecureBankv2 must find at least the known issues
  (hardcoded credentials, exported components, debuggable, allowBackup, insecure storage, weak crypto)
- Scoring tests with fixed finding sets
- Detection benchmark: `backend/benchmark/expected.yaml` lists bugs confirmed by reading each sample
  app's decompiled code. When adding a check, add the bugs it should catch there and run
  `./scripts/benchmark.sh`; recall must not drop and `absent` (false-positive guards) must stay clean
- AI layer tests use a mocked client; never call the real API in tests

## Demo checklist

- [ ] InsecureBankv2 and DIVA pre-scanned and cached (instant result)
- [ ] One fresh live upload works in under 60 s
- [ ] Works offline except for AI (AI failure is handled gracefully)
- [ ] PDF export opens correctly
- [ ] GitHub Action run shown failing on a PR with a hardcoded key, then passing after the fix
- [ ] (stretch) Protect SDK sample app detects a rooted emulator / Frida

## Instructions for Claude

- Read this file before every task; keep the MVP working at all times
- When adding a check, add the YAML rule (or analyzer), its MASVS mapping, a fix suggestion and tests in the same change
- Prefer simple, readable code over clever abstractions — this is a hackathon
- Write complete files rather than partial snippets when creating or rewriting a module
- Do not add new dependencies without a clear reason; mention any you add
- Do not change the `Finding` model or scoring weights without updating tests and the frontend types
- If a decompiler or tool behaves unexpectedly, handle it gracefully and log it; never crash a scan