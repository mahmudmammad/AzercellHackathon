# Panopticon: Mobile App Security Scanner

**Scan → Fix → Protect.** Upload an Android APK and get a graded security report in about a minute.
Every finding is mapped to OWASP MASVS, explained in plain language by Claude, and comes with a
Kotlin fix.

> Hackathon track A1: Mobile Application and Endpoint Security

---

## 1. Setup and run

### Quick start with Docker (recommended)

You need **Docker Desktop** (or Docker Engine with Compose v2) and **Git**. Nothing else: Java,
apktool, jadx and Python are all inside the container.

```bash
# 1. Get the code
git clone <repo-url> panopticon
cd panopticon

# 2. Configure (optional: only needed for the AI explanations)
cp .env.example .env
#    then put your key in .env:  ANTHROPIC_API_KEY=sk-ant-...

# 3. Download the sample vulnerable apps (InsecureBankv2, DIVA, OVAA, AndroGoat, InjuredAndroid)
./scripts/fetch_samples.sh

# 4. Build and start everything
docker compose up --build
```

Open **http://localhost:5173**, then either drop an APK on the page or click **Scan** next to a
sample app.

- The first build takes a few minutes, because it downloads a JDK, apktool and jadx.
- The first scan of an app takes 20–70 s, depending on its size. Scanning the same APK again is instant (cached).
- To stop: `Ctrl+C`, or `docker compose down` if you started it with `-d`.
- Scan results are kept in `./data/`. Delete that folder to start fresh.

| Service | URL | What it is |
|---|---|---|
| Web app | http://localhost:5173 | React UI (proxies `/api` to the backend) |
| Backend API | http://localhost:8000 | FastAPI; interactive docs at http://localhost:8000/docs |

**Without an API key** everything still works except the AI review: the report shows rule-based
findings only. Findings are never blocked on the AI.

### Configuration (`.env`)

| Variable | Required | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | No | Enables the Claude review (explanations, false-positive triage, Kotlin fixes) |
| `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` | No | Use a compatible gateway instead of the official API |
| `ANTHROPIC_MODEL` | No | Model to use (default `claude-opus-5-5`) |

### Running without Docker (for development)

Use this when you want hot reload. You need:
- Python 3.11+, Node 20+, Java 17+
- [apktool](https://apktool.org) 2.9+ and [jadx](https://github.com/skylot/jadx) 1.5+ on your `PATH` (or set `APKTOOL_BIN` / `JADX_BIN`)
- for PDF export, the Pango libraries (macOS: `brew install pango`; Debian/Ubuntu: `apt install libpango-1.0-0 libpangoft2-1.0-0`)

```bash
# Backend: http://localhost:8000
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload

# Frontend: http://localhost:5173 (in a second terminal)
cd frontend
npm install
npm run dev
```

Without apktool/jadx the backend starts, but scans fail. Without Pango, PDF export returns a clear
"not available" error; HTML and JSON export still work.

---

## 2. Using it

1. **Scan**: upload an APK (max 150 MB) or click a sample. The progress page shows
   *Decompiling → Analyzing → Scoring → AI review*.
2. **Read the report**: grade A–F, a MASVS radar chart, and findings grouped by category. Each
   finding has its severity, the code with the line highlighted, an explanation and a Kotlin fix.
   Filter by severity with the chips at the top.
3. **Export**: open the **Export** tab in the left bar and download the report as **PDF**,
   **HTML** (one self-contained file) or **JSON**.
4. **History**: every past scan, newest first.

### API

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/scans` | Upload an APK (`multipart/form-data`, field `file`); returns the scan status |
| `GET` | `/api/scans/{id}` | Status, current step and result; the UI polls this every second |
| `GET` | `/api/scans/{id}/report.pdf` | PDF report |
| `GET` | `/api/scans/{id}/report.html` | HTML report (`?download=1` to save as a file) |
| `GET` | `/api/scans` | Recent scans |
| `GET` | `/api/samples` | Bundled sample APKs |
| `POST` | `/api/samples/{name}/scan` | Scan a sample |
| `GET` | `/api/checks` | Number of checks per MASVS category |
| `GET` | `/api/health` | Health check |

```bash
curl -F file=@app.apk http://localhost:8000/api/scans           # start a scan, note the "id"
curl http://localhost:8000/api/scans/<id>                       # poll until "status": "done"
curl -o report.pdf http://localhost:8000/api/scans/<id>/report.pdf
```

---

## 3. How it works

```
APK ──► safety checks ──► apktool + jadx ──► analyzers ──► dedupe ──► MASVS scoring ──► report
        (zip-slip,        (in parallel,      (manifest,                (caps: critical → F,     │
         150 MB limit)     120 s each)        rules, entropy,           high → D)                ▼
                                              resilience)                              Claude review
                                                                                       (async, masked
                                                                                        snippets only)
```

- **Decompile:** `apktool` recovers the manifest, resources, assets and native libraries; `jadx`
  recovers Java source. If one tool fails, the scan continues with the other's output.
- **Analyze:** four analyzers.
  - **Manifest checks** read the manifest's structure: debuggable, backups, exported components,
    deep links, FileProvider paths, permissions, minSdk.
  - **YAML pattern rules** (`backend/app/rules/*.yaml`) cover secrets, crypto, storage, network,
    platform and code. Secret rules also search `assets/` and text extracted from native `.so`
    libraries.
  - **Entropy detection** flags random-looking strings that may be secrets.
  - **Missing-protection checks** report no root detection or no certificate pinning.

  Known library code (AndroidX, Google, Kotlin, OkHttp, Flutter and others) is skipped.
- **Score:** each MASVS category starts at 100 (critical −40, high −20, medium −10, low −3). The
  overall score is their average, capped at F by any critical finding and at D by any high.
- **AI review:** Claude explains each finding, flags likely false positives (which then stop
  counting against the score) and suggests a fix. The report is usable before this finishes.

This is **static analysis**: the app is read, never executed. Flutter and React Native apps get a
"partial scan" warning, because their main logic isn't in Java code.

Architecture diagrams for business readers ([`diagram_business.pdf`](docs/diagrams/diagram_business.pdf))
and engineers ([`technical/diagram_texniki.pdf`](docs/diagrams/technical/diagram_texniki.pdf)) are in
`docs/diagrams/`.

### What it checks

62 checks across the six OWASP MASVS categories, including:

| Category | Examples |
|---|---|
| Storage | Hardcoded secrets (AWS, Google, OpenAI, Stripe, GitHub, Slack and about 14 more services), passwords in SharedPreferences, sensitive logs, external storage, unencrypted SQLite, clipboard |
| Crypto | ECB mode, DES/RC4, MD5/SHA-1, hardcoded keys and IVs, insecure `Random` |
| Network | Trust-all TrustManager, allow-all HostnameVerifier, `http://` URLs, cleartext or user-CA network config |
| Platform | Exported components, intent redirection, deep links, broad FileProvider paths, provider path traversal, implicit broadcasts, mutable PendingIntents, WebView risks |
| Code | SQL injection, shell command injection, dynamic code loading, outdated minSdk |
| Resilience | Debuggable build, no root/tamper detection |

---

## 4. Testing

```bash
cd backend
pytest -q                          # unit tests (every rule has a positive and a negative example)
ruff check . && ruff format .      # lint and format
mypy app                           # types

cd ../frontend
npm run lint && npm run build
```

### Detection benchmark

`backend/benchmark/expected.yaml` lists **81 real vulnerabilities**, confirmed by reading the
decompiled code of five deliberately vulnerable apps. Each app also has "absent" checks that catch
false alarms. Run it inside Docker (it uses the container's apktool and jadx and your local code):

```bash
./scripts/fetch_samples.sh
./scripts/benchmark.sh                 # all apps
./scripts/benchmark.sh --app OVAA      # one app
```

Current result: **81/81 caught, 0 false alarms**. The rules were tuned on these same apps, so
treat this as a regression check rather than a real-world accuracy number.

---

## 5. Project layout

```
backend/
  app/
    api/          FastAPI routes (scans, samples, reports)
    decompile/    apktool + jadx runner, zip-slip checks
    analyzers/    manifest, entropy, resilience analyzers; ScanContext
    rules/        YAML rules + loader (add a regex check without Python)
    scoring/      MASVS scoring (deterministic, unit-tested)
    ai/           Claude review: batching, masking, validation
    report/       Jinja2 HTML template + WeasyPrint PDF
    pipeline.py   decompile → analyze → score → AI
  benchmark/      detection benchmark (expected.yaml + runner)
  tests/
frontend/src/
  pages/          Upload, Progress, Report, History, Export
  components/     FindingCard, RadarChart, Sidebar, ...
  api/            typed API client (mirrors the Pydantic models)
scripts/          fetch_samples.sh, benchmark.sh
docs/            architecture diagrams (PDF) and architecture overview page
samples/          downloaded APKs (gitignored)
```

### Adding a check

1. Add a rule to `backend/app/rules/<area>.yaml` with `id`, `severity`, `masvs`, `pattern`,
   `description`, `recommendation` and `fix_kotlin`. Complex checks go in `backend/app/analyzers/`.
2. Add a positive and a negative example to `backend/tests/test_rules.py`.
3. If one of the sample apps has this bug, add it to `backend/benchmark/expected.yaml`, then run
   `./scripts/benchmark.sh`.

Changing rules automatically invalidates cached results, so you don't need to clear `data/`.

---

## 6. Security of the scanner

APKs are treated as untrusted input:
- Nothing from an APK is ever executed; it is only decompiled and read.
- Each scan gets its own temporary directory, which is deleted afterwards. Zip entries with `..`
  or absolute paths are rejected.
- Limits: 150 MB upload, 120 s per tool, and caps on the number and size of files read.
- Decompilers run as a non-root user in the container.
- Secrets are masked (`AIza****ld7A`) in the UI, reports, logs and AI prompts. Only short
  snippets around a finding are sent to the AI, never whole files.

---

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| Port 5173 or 8000 already in use | Stop the other process, or change the `ports` in `docker-compose.yml` |
| Sample buttons are missing | Run `./scripts/fetch_samples.sh`, then reload the page |
| "AI unavailable" in the report | Check `ANTHROPIC_API_KEY` in `.env`, then `docker compose up -d` to restart. The rest of the report still works |
| PDF export says "not available" | Only happens outside Docker: install Pango (see [Running without Docker](#running-without-docker-for-development)) |
| A scan takes longer than a minute | Large apps take longer to decompile. Rescanning the same APK is instant |
| Scan failed: "not a valid APK" or "no AndroidManifest.xml" | The file isn't an Android APK. Check that you uploaded the `.apk`, not an `.aab` bundle |
| Scan failed: "Unsafe zip entry" | The APK contains path-traversal entries (`../`) and was rejected on purpose |

---

