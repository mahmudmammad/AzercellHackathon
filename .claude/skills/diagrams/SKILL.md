---
name: diagrams
description: Generate or refresh PlantUML architecture diagrams for Panopticon and save them in docs/diagrams/. Use when the user asks for an architecture diagram, component diagram, sequence diagram, data model diagram, PlantUML/UML, or asks to "update the diagrams" after code changes.
---

# Panopticon architecture diagrams

Write PlantUML diagrams that match the code **as it exists now**, and save them in the repo.

## Where the files go

```
docs/diagrams/
├── README.md               # index: one line per diagram + how to render
├── overview.puml           # BUSINESS: Scan → Fix → Guard → Protect, built vs planned
├── scan-journey.puml       # BUSINESS: step-by-step what happens to an uploaded app
└── technical/
    ├── components.puml     # containers, packages, modules, external systems
    ├── scan-sequence.puml  # upload → decompile → analyze → score → AI → poll
    └── data-model.puml     # Pydantic models in backend/app/models.py (+ SQLite table)
```

## Audience: business by default

Make business-level diagrams unless the user asks for technical or engineering detail.
Business diagrams go at the top of `docs/diagrams/`, and technical diagrams go in `docs/diagrams/technical/`.

Rules for business diagrams:
- **No jargon.** Leave out file names, function names, API routes, class names, and tool names
  (no "FastAPI", "jadx", "SQLite", "MASVS-STORAGE-1"). Say what happens, not how it is coded:
  "Open up the app and read its code", not "decompile with apktool/jadx".
- **About 8 boxes or fewer per diagram**, with one short sentence in each. Use the words "app", "report",
  "grade A–F", "security problems" and "AI explains".
- Prefer simple shapes: rounded rectangles with arrows, or an activity flow (`start` / `:step;` / `stop`).
  Avoid sequence diagrams, class diagrams and UML stereotypes for business readers.
- Show the value: time to result, grade, plain-language fixes, and what is safe (the app is never run,
  and secrets are hidden from the AI).
- Use color for status: green (`#D6F5E3`) means working today, and a grey dashed box means planned. Add a legend.
- Use a large font (`skinparam defaultFontSize 16`), because these diagrams are shown on projectors and in slides.
- Every number or claim (such as the count of checks or the scan time) must be checked against the code or CLAUDE.md.
  If it can't be checked, use vague wording ("dozens of checks") rather than an invented number.

If the user asks for a different diagram (deployment, analyzer class diagram, frontend pages, CI flow),
add a new `docs/diagrams/<kebab-name>.puml` and list it in `README.md`.
Update existing files in place. Don't create near-duplicates.

## Steps

1. **Read the code, not just CLAUDE.md.** CLAUDE.md describes the plan. The diagram must show what is built.
   - Layout: `find backend/app frontend/src -type f -not -path '*/node_modules/*' | sort`
   - Wiring: `backend/app/main.py`, `backend/app/api/*.py`, `backend/app/pipeline.py`,
     `backend/app/analyzers/__init__.py` (registry), `backend/app/db.py`
   - Public symbols: `grep -n "^def \|^class \|^async def " backend/app/**/*.py`
   - Models: `backend/app/models.py`. Frontend API: `frontend/src/api/client.ts`, `types.ts`
   - Infra: `docker-compose.yml`, `backend/Dockerfile`, `frontend/vite.config.ts`
   - Optional parts: check whether `backend/cli.py`, `backend/app/report/` templates, `action/` and `protect/` exist.
2. **Planned parts**: draw a component from CLAUDE.md that doesn't exist yet only if the user wants planned work shown.
   Then mark it with a dashed border and the stereotype `<<planned>>`
   (`skinparam component<<planned>> { BorderStyle dashed; FontColor #888 }`).
   Never draw a planned part as if it were built.
3. **Write the `.puml` files.** Conventions:
   - Start with `@startuml <Name>` and `!theme plain`. Set `skinparam shadowing false`.
   - Use the real module, function and route names in technical diagrams (e.g. `pipeline.run_scan()`, `POST /api/scans`).
   - Technical diagrams: show the security boundaries. apktool/jadx are called with `subprocess` argument lists,
     and only masked snippets are sent to the Anthropic API.
   - Keep each diagram readable on a projector: aim for about 40 elements or fewer, and split a diagram that grows bigger.
4. **Check the syntax by rendering**, if possible (never fail the task because rendering is unavailable):
   - `plantuml -tsvg docs/diagrams/*.puml` if `plantuml` is installed, or
   - `java -jar plantuml.jar -tsvg docs/diagrams/*.puml` if a jar is available, or
   - skip rendering and tell the user to open the files with the PlantUML IDE plugin or https://www.plantuml.com/plantuml.
   Rendered `.svg` files go next to the `.puml` files. Only commit them if the user asks.
   Don't add new dependencies to do the rendering.
5. **Update `docs/diagrams/README.md`** with the list of diagrams. List the parts that are planned
   but not built yet, so readers know what is missing.
6. **Reply** with the files changed and what each diagram shows. Show the PlantUML inline only for a diagram that is new or substantially changed.
