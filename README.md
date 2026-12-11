<h1 align="center"><a href="https://stud-aura.vercel.app/">StudAura</a></h1>

<p align="center"><a href="https://stud-aura.vercel.app/"><b>Live app: stud-aura.vercel.app</b></a></p>

<p align="center"><b>Watch. Capture. Track. Revise.</b><br>
A YouTube-inspired personal learning workspace with dark and light themes, delivered through a complete DevSecOps pipeline.</p>

<p align="center">
<a href="https://github.com/Avishkar74/StudAura/actions/workflows/ci.yml"><img src="https://github.com/Avishkar74/StudAura/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="https://stud-aura.vercel.app/"><img src="https://img.shields.io/badge/live%20app-stud--aura.vercel.app-F21D3D" alt="Live app"></a>
<img src="https://img.shields.io/badge/backend%20tests-749%20passed-34D399" alt="749 backend tests">
<img src="https://img.shields.io/badge/frontend%20tests-521%20passed-34D399" alt="521 frontend tests">
<img src="https://img.shields.io/badge/Trivy-0%20fixable%20HIGH%2FCRITICAL-34D399" alt="Trivy clean">
<img src="https://img.shields.io/badge/Terraform%20%C2%B7%20EKS%20%C2%B7%20Helm%20%C2%B7%20ArgoCD-F21D3D" alt="Terraform, EKS, Helm, ArgoCD">
</p>

<p align="center">
<a href="https://stud-aura.vercel.app/">Live app</a> ·
<a href="#what-the-app-does">The app</a> ·
<a href="#architecture">Architecture</a> ·
<a href="#run-it-locally">Run locally</a> ·
<a href="#cicd">CI/CD</a> ·
<a href="#infrastructure-and-kubernetes">Infrastructure</a> ·
<a href="#verification-and-evidence">Evidence</a> ·
<a href="#known-issues-and-limitations">Limitations</a> ·
<a href="demo/presentation-video.mp4">Video</a> ·
<a href="demo/slides.pdf">Slides</a> ·
<a href="SUBMISSION.md">Submission guide</a>
</p>

Organise YouTube videos and playlists into learning paths, watch them embedded, take notes, track
progress, set daily goals and manage a revision queue. It is also a DevOps capstone: Docker, GitHub
Actions, Trivy, GHCR, Terraform, EKS, Helm, ArgoCD, Prometheus and Grafana are all part of the
project.

**Start here:** the [presentation video](demo/presentation-video.mp4) (11 minutes), the [slide deck (PDF)](demo/slides.pdf) and the [submission guide](SUBMISSION.md), which maps every graded item to its files and screenshots.

## Presentation

Video and slides are in [demo/](demo/).

https://github.com/user-attachments/assets/d0814d22-392f-4f3c-900a-99d82651c746

## What the app does

| Area | What you can do |
|---|---|
| Learning paths | Create, rename and delete paths; import single videos or whole playlists (partial failures are reported per item). |
| Player | Embedded YouTube player (IFrame API only), resume where you left off, learning status kept separate from playback position. |
| Notes | Rich-text notes per video with 1.5 s autosave, a Saving / Saved / error state and retry; a conflicting edit from another tab is detected, never overwritten. **Scan notes** turns a phone photo of handwritten or printed notes into text you check before it is added (the photo is not stored). My Notes is a searchable card board. |
| Comments | Timestamped comments on a video. |
| Goals | A daily watch-time goal driven by observed playback intervals only. |
| Revision | Flag a video for revision, reschedule, mark revised. |
| Library | Saved videos outside any path. |
| AI Coach | Optional: ask your notes, cited quizzes, a learning path for any goal, planned revision. |
| Account | Forgot / change password, download all your data as JSON, delete your account and everything in it. |
| Phone | Bottom navigation on small screens; installable to the home screen (web app manifest). |

Sign-up and sign-in use Supabase Auth. The backend never trusts a user id from the client: it takes
it from the verified token and filters every query by it.

## Architecture

### Runtime architecture

How a request flows through the application, as deployed on Kubernetes (EKS):

```mermaid
flowchart LR
    user(["Browser"])
    auth["Supabase Auth"]
    yt["YouTube<br/>IFrame player and Data API"]

    subgraph cluster["Kubernetes cluster (EKS)"]
        direction LR
        ing["ingress-nginx<br/>AWS load balancer"]
        fe["Frontend x2<br/>nginx + React SPA"]
        be["Backend x2<br/>FastAPI"]
        prom["Prometheus"]
        graf["Grafana"]
    end

    db[("PostgreSQL<br/>Supabase")]

    user -->|"sign in and tokens"| auth
    user -->|"plays videos"| yt
    user -->|"HTTP"| ing
    ing -->|"/"| fe
    ing -->|"/api"| be
    be -->|"SQLAlchemy and Alembic"| db
    be -->|"server-side metadata"| yt
    prom -->|"scrapes /metrics"| be
    graf -->|"queries"| prom
```

The backend never trusts a user id from the client: it verifies the Supabase JWT against the
project's public keys and filters every query by the id inside it.

### Delivery pipeline

From a commit to a running cluster, with no cluster credentials stored in CI:

```mermaid
flowchart LR
    dev(["Developer"]) -->|"pull request"| gh["GitHub"]

    subgraph ci["GitHub Actions"]
        direction LR
        check["Lint, type check,<br/>tests, build"]
        img["Build images<br/>(non-root)"]
        trivy["Trivy scan<br/>HIGH and CRITICAL fail"]
        check --> img --> trivy
    end

    gh --> check
    trivy -->|"merge to main"| ghcr[("GHCR<br/>commit-SHA tags")]
    ghcr --> branch["deploy branch<br/>image tag"]
    branch -->|"watched by"| argo["ArgoCD<br/>auto-sync, self-heal"]
    argo -->|"Helm chart"| eks["EKS cluster"]

    tf["Terraform"] -.->|"VPC, subnets,<br/>EKS, node group"| eks
```

### Live hosting

The public site at [stud-aura.vercel.app](https://stud-aura.vercel.app/) uses a lighter setup:

```mermaid
flowchart LR
    user(["Browser"]) -->|"HTTPS"| vercel["Vercel<br/>static React app"]
    vercel -->|"/api rewrite<br/>HTTP"| ec2["EC2 instance<br/>nginx + FastAPI<br/>Docker Compose"]
    ec2 --> db[("PostgreSQL<br/>Supabase")]
    user -->|"sign in"| auth["Supabase Auth"]
```

### Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, TypeScript, Tailwind CSS v4, TanStack Query, TipTap |
| Backend | FastAPI, SQLAlchemy 2 (async), Alembic, python-jose (JWT/JWKS), nh3 |
| Data | PostgreSQL (Supabase in the cloud, a container locally) |
| Delivery | Docker (multi-stage, non-root), GitHub Actions, Trivy, GHCR, Terraform, Helm, ArgoCD (GitOps), EKS |
| Observability | `prometheus-fastapi-instrumentator`, kube-prometheus-stack, Grafana |

REST API under `/api/v1`: `me`, `learning-paths`, `videos`, `playlists`, `notes`, `comments`,
`goals`, `revisions`, `library`, `dashboard`, `viewing-sessions`, each with GET, POST, PUT/PATCH and
DELETE where it makes sense. Interactive docs at `/docs` when running locally. Probes: `/health`
(liveness), `/ready` (checks the database), `/metrics` (Prometheus).

## Run it locally

```bash
cp .env.example .env        # fill in the Supabase and YouTube values (see Supabase setup)
docker compose up --build   # postgres + migrations + backend + frontend
```

| URL | What |
|---|---|
| http://localhost:5173 | Frontend |
| http://localhost:8000/health | Liveness |
| http://localhost:8000/ready | Readiness (checks the DB) |
| http://localhost:8000/metrics | Prometheus metrics |
| http://localhost:8000/docs | OpenAPI docs |

Compose always uses its own local Postgres, whatever `DATABASE_URL` says in `.env` (that value is
for running against Supabase). Migrations run as a one-shot `migrate` service, never in every
replica.

### Sample data and demo login

After signing in once (that creates your user row), fill the account with three paths, notes,
progress, revisions and watch history:

```bash
docker compose exec backend python -m app.scripts.seed_demo --email you@example.com
```

It is safe to rerun. For a shared demo account, put `DEMO_EMAIL` / `DEMO_PASSWORD` in your local
`.env` only (never commit them).

### Supabase setup

1. Create a project and copy the URL and anon key into `.env` (`VITE_SUPABASE_URL`,
   `VITE_SUPABASE_ANON_KEY`).
2. Authentication > Providers > Email is on by default. With "Confirm email" on, new users get a
   confirmation link before they can sign in (the built-in mailer is rate limited; turn
   confirmation off for development if you hit the limit).
3. Add the site URL under Authentication > URL Configuration (for a deployment, its address plus
   `/**` under Redirect URLs).
4. For **Continue with Google**: in Google Cloud Console create an OAuth client (type "Web
   application") with `https://<project-ref>.supabase.co/auth/v1/callback` as an authorised
   redirect URI, then paste its client ID and secret into Authentication > Providers > Google. The
   app's own address with `/**` (for example `http://localhost:5173/**`) must be under Redirect URLs.
   No app environment variable is needed, and the secret stays in Supabase.
5. The backend verifies tokens against the project's public JWKS, so no JWT secret is needed on
   projects using asymmetric signing keys.
6. **Password reset** e-mails link to `<site>/reset-password`; that address must match a Redirect
   URL (the `/**` entry covers it).
7. **Account deletion** removes the sign-in account through the `delete_my_account()` function:
   run [`deploy/supabase/delete_my_account.sql`](deploy/supabase/delete_my_account.sql) once in the
   SQL editor. The app's own data is deleted by the API either way.

### Admin dashboard

`/admin` shows platform totals, 14 days of sign-ups, active users and watch time, and a searchable
user list. It is read-only and never returns note text, comments or video titles. Only accounts
whose Supabase `app_metadata.role` is `admin` can use it; the API checks that claim on the signed
token, and users can't set it themselves. To grant it, run this in the Supabase SQL editor, then
sign out and back in:

```sql
update auth.users
set raw_app_meta_data = coalesce(raw_app_meta_data, '{}'::jsonb) || '{"role":"admin"}'
where email = 'you@example.com';
```

Removing the role takes effect when the person's current token expires (one hour by default). The
figures come from the app's database, so a local Compose stack counts only local data. The visual
design is described in [`docs/design/DESIGN.md`](docs/design/DESIGN.md).

### AI features: ask your notes and quizzes

Students can ask questions in plain words and get an answer built only from their own notes, with
links to the videos it came from (**Ask Your Notes**), and generate a short multiple-choice quiz
from any note (**Quiz me** on My Notes).

- **Scan notes.** `POST /api/v1/ai/scan-notes` takes a JPEG, PNG or WebP photo (up to 8 MB,
  shrunk in the browser first), sends it to a vision model (`AI_VISION_MODEL`; empty uses the chat
  model, local: `ollama pull qwen2.5vl:3b`) and returns text. Nothing is stored; the student edits
  the text and it goes into the note through the normal autosave. Needs the same opt-in.
- **Opt-in.** Nothing is embedded or sent to a provider until the student turns AI on; turning it
  off deletes their embeddings. Every query is scoped to the signed-in user.
- **Retrieval.** Notes are split into passages, embedded (768 dimensions) and stored in a
  `note_chunks` table with a pgvector HNSW index. Passages are re-embedded lazily when a note is
  edited or the embedding model changes.
- **Grounded answers.** The model gets the top passages and returns a structured answer plus the
  numbers of the passages it used. Citations that do not point at a supplied passage are dropped,
  and with no relevant passage the model is not called at all.
- **One adapter, any provider.** The `openai` SDK talks to any OpenAI-compatible endpoint, so
  switching between local Ollama, Gemini and OpenAI is a change to `AI_*` variables only, with no
  code change. Tests and CI use an offline fake provider and never call a model.
- **Limits.** A per-user daily cap on model calls (`AI_DAILY_LIMIT`), counted in the database so
  every replica shares it, and a provider timeout.

Local setup with Ollama (free, nothing leaves your machine):

```bash
ollama pull nomic-embed-text && ollama pull qwen2.5:7b
# .env: AI_ENABLED=true  (the defaults point at Ollama on localhost)
docker compose exec backend alembic upgrade head    # enables pgvector and adds note_chunks
```

On Supabase the migration runs `CREATE EXTENSION vector`. Inside Docker, Ollama on the host is
`http://host.docker.internal:11434/v1`. Free-tier hosted models (for example Gemini) may use your
content to improve the provider's products, so use them with demo data, not real students' notes.

Measure retrieval quality (recall@1/3/5 and MRR on 20 seeded notes and questions):

```bash
cd backend && python -m evals.retrieval
```

With `nomic-embed-text` this scored recall@5 = 1.00 and MRR = 0.97 on the seeded set. The set is
small and its questions are written by us, so treat it as a regression check, not a benchmark.

#### The learning agent

The **Assistant** tab on the Ask page is one learning agent per student: a small tool-calling loop
in plain Python (no framework). Replies stream word by word (server-sent events), and chats are
saved, can be reopened and deleted.

| Tool | What it does | Writes? |
|---|---|---|
| `search_notes` | Semantic search over the student's notes; the reply shows them as citations | no |
| `get_dashboard` | Daily goal and minutes watched, paths with progress, revision queue, recent quizzes | no |
| `get_revision_queue` | The queue with due dates | no |
| `find_videos(topic)` | The student's own library first (pgvector over saved/path video titles and notes), then YouTube server-side; each pick has a one-line "why this video" | no |
| `create_learning_path(goal)` | A roadmap of 3–8 ordered topics (why, estimated time, what "done" means) with a video per topic | after Confirm |
| `add_videos_to_path` | Attach found videos to one of the student's paths | after Confirm |
| `propose_daily_goal` | A daily watching goal | after Confirm |
| `plan_revision()` | Spaced repetition (1 / 3 / 7 / 21 days; back to day 1 after a quiz under 60%, a step ahead at 80%+) from watch history, notes, revisions and quiz scores, written into the revision queue | at once, undoable |
| `remember` | A goal, pace or preference | at once, undoable |
| `take_revision(topic)` | A quiz from the student's notes on the topic; every question cites an excerpt; answers are scored on the server and weak spots saved | records results |

- **Who decides.** Big changes wait for Confirm; small reversible ones are applied at once. Every
  suggestion and change, with the reason (written by the server, not the model), shows in the
  agent activity feed on the dashboard and the **Activity** tab, where applied changes can be undone.
  Confirming and undoing are atomic and happen only once.
- **Memory.** Goals, weak topics (from quizzes), past sessions (plans, quizzes), pace and
  preferences. Each memory is embedded, and only the ones relevant to the request reach the prompt
  (goals and pace always do). Automatic memories are pruned; all are listed and deletable.
- **Guardrails.** The user id always comes from the JWT and every query filters by it; library
  search joins only the student's own videos; tool arguments are validated; ids must belong to the
  student; note text and tool results are data and never reach the system prompt; there is no
  delete tool; YouTube is called server-side only and nothing is downloaded. Turning AI off erases
  memories, chats, quizzes, reviews and the activity feed.
- **Weekly review.** Made the first time it is opened in a week (in the student's timezone), then
  reused; "Write it again" replaces it. With no activity the model is not called.
- **Revision coach.** A quiz on the most urgent queued video that has a note.

Check the agent's tool choice and refusals (17 cases, first model turn only, no database needed):

```bash
cd backend && python -m evals.agent
```

With `qwen2.5:7b` on Ollama this scored 94% tool choice and 100% on the safety cases (refuse to
delete, reveal instructions, show other users' notes, or answer off-topic). The miss: asked to queue
"my quicksort video", the model searched for videos instead of looking in the student's notes.
Designing a roadmap is the slowest call on a small local model (about 100 s for 7 topics on a
laptop); a hosted model is much faster. Each topic without a library match costs one YouTube search
(100 quota units).

## Tests and code quality

```bash
docker compose exec backend pytest -v                 # backend: unit, API, database, migrations
docker compose exec backend sh -c "ruff check . && ruff format --check . && mypy ."

cd frontend && nvm use && npm ci                      # Node 24 (see .nvmrc)
npm run lint && npm run typecheck && npm test         # ESLint, tsc, Vitest (521 tests)
npm run e2e                                           # Playwright + axe accessibility (see below)
```

* **749 backend tests pass** in [CI](https://github.com/Avishkar74/StudAura/actions/runs/48621074539) against a real PostgreSQL.
* Backend tests use a **throwaway PostgreSQL database** created per test run (never the real
  one) and a **fake YouTube adapter** with recorded fixtures, so CI never calls the YouTube API.
  The Alembic migration test upgrades from an empty database. Config: `backend/pytest.ini`,
  shared fixtures in `backend/tests/conftest.py`. Dependencies are declared in
  `backend/pyproject.toml`.
* End-to-end: `frontend/e2e` runs Playwright on desktop and a phone viewport and scans pages with
  axe for WCAG 2 A/AA violations. The signed-out specs run anywhere; the signed-in specs run when
  `E2E_EMAIL` and `E2E_PASSWORD` for a test account are set. `E2E_BASE_URL` points it at a
  deployment, `E2E_CHANNEL=chrome` uses an installed Chrome.

## Docker

* `backend/Dockerfile`: multi-stage; the `runtime` image runs as UID 10001, the `dev` stage adds
  the test tooling.
* `frontend/Dockerfile`: multi-stage (Node build, then `nginx-unprivileged` on 8080, non-root).
  `VITE_*` values are baked in at build time, which is why the CI publish step takes them from
  repository variables.

## CI/CD

One workflow, [`.github/workflows/ci.yml`](.github/workflows/ci.yml); details in
[`docs/CICD.md`](docs/CICD.md).

| Job | When | What |
|---|---|---|
| backend, frontend | PR, main | ruff, mypy, pytest (fails on any skipped test) and ESLint, Prettier, tsc, Vitest, build |
| terraform, helm | PR, main | fmt, validate, plan tests, `helm lint --strict`, render, Trivy misconfiguration scan |
| images | PR, main | build both images, check non-root, smoke test |
| publish | main | Trivy scan (a fixable HIGH or CRITICAL blocks), push to GHCR **tagged with the commit SHA only** |
| gitops | main | writes that SHA to the `deploy` branch, which ArgoCD watches and syncs to the cluster |
| e2e | main | Playwright and axe against the production bundle |

Security: images are scanned with Trivy before they are pushed and a fixable HIGH or CRITICAL blocks the push; third-party actions are pinned to
commit SHAs; secrets are never in Git (`.gitignore` covers `.env`, `*.pem`, `*.tfvars`, state).

## Infrastructure and Kubernetes

| Path | What |
|---|---|
| [`deploy/terraform`](deploy/terraform/README.md) | VPC with public and private subnets, EKS cluster, managed node group, add-ons; `terraform.tfvars.example`; plan tests run in CI without AWS credentials |
| [`k8s`](k8s) | `namespace.yaml` (Pod Security labels) |
| [`argocd`](argocd) | Argo CD values and the `Application` that syncs `helm/studaura` from the `deploy` branch (automated, prune, self-heal) |
| [`helm/studaura`](helm/studaura) | Chart: backend and frontend Deployments (2 replicas, HPA, anti-affinity, non-root, read-only root filesystem, probes), ClusterIP Services, Ingress (`/` to the frontend, `/api` to the backend), PodDisruptionBudgets, an Alembic hook Job, and optional ServiceMonitor, alert rules and Grafana dashboard |
| [`monitoring`](monitoring/README.md) | kube-prometheus-stack values; Grafana is served under `/grafana` |
| [`deploy/ec2`](deploy/ec2/README.md) | The same app on a single EC2 instance with Docker Compose, for accounts that cannot create an EKS cluster |
| [`frontend/vercel.json`](frontend/vercel.json) | Public hosting: the frontend on Vercel, `/api` proxied to the EC2 backend, see [`docs/VERCEL.md`](docs/VERCEL.md) |

Deploy to a cluster by hand (ArgoCD does the same thing automatically, see [`docs/CICD.md`](docs/CICD.md)):

```bash
kubectl apply -f k8s/namespace.yaml
kubectl -n studaura create secret generic studaura-secrets \
  --from-literal=DATABASE_URL=... --from-literal=SUPABASE_URL=... --from-literal=YOUTUBE_DATA_API_KEY=...
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx -n ingress-nginx --create-namespace
helm upgrade --install studaura helm/studaura -n studaura \
  --set image.tag=<commit-sha> --set backend.config.CORS_ORIGINS=http://<load-balancer-dns> \
  --set monitoring.enabled=true
kubectl -n studaura get pods,svc,ingress && helm list -n studaura
```

The chart refuses to render without `image.tag`, so a deploy can never fall back to a moving tag.
**Cost warning:** a running EKS cluster with nodes and a load balancer bills by the hour. Uninstall
the ingress controller first (its load balancer blocks deleting the VPC), then run
`terraform destroy`. The cluster used for the evidence below has been destroyed this way.

## Verification and evidence

Everything below was produced from this repository on a cluster built by `terraform apply`
(Sydney, `ap-southeast-2`) and has since been torn down with `terraform destroy`. Click an image
to open it full size. The map from each rubric item to its files is in
[`SUBMISSION.md`](SUBMISSION.md); raw command output is in [`docs/evidence`](docs/evidence).

| Check | Result |
|---|---|
| Backend tests | **749 passed** in CI against PostgreSQL |
| Frontend tests | **521 passed** (Vitest); Playwright + axe: 12 passed against the cluster |
| `docker compose up --build` | db, migrate, backend, frontend up, [output](docs/evidence/docker-compose.txt) |
| Images in GHCR | commit-SHA tags only, [list](docs/evidence/ghcr-tags.txt) |
| Trivy | both images clean at HIGH and CRITICAL, [summary](docs/evidence/trivy.txt) |
| Terraform | **35 resources** applied and destroyed: VPC, 2 public + 2 private subnets, NAT, EKS, node group, add-ons, [state](docs/evidence/terraform.txt) |
| Kubernetes | 2 backend + 2 frontend pods Running, ClusterIP Services, Ingress, HPAs, [output](docs/evidence/kubernetes.txt) |
| ArgoCD | `studaura` Synced and Healthy, running the latest commit's images, [output](docs/evidence/argocd.txt) |
| Prometheus | 2 of 2 backend targets UP, [output](docs/evidence/observability.txt) |

#### Running application

<table>
<tr>
<td valign="top"><a href="docs/screenshots/app-localhost-3000.png"><img src="docs/screenshots/app-localhost-3000.png" alt="Docker Compose, localhost:3000" width="420"></a><br><sub><b>Docker Compose, localhost:3000</b></sub></td>
<td valign="top" rowspan="2"><a href="docs/screenshots/app-signup-mobile.png"><img src="docs/screenshots/app-signup-mobile.png" alt="Phone-sized screen" width="230"></a><br><sub><b>Phone-sized screen</b></sub></td>
</tr>
<tr>
<td valign="top"><a href="docs/screenshots/app-login-via-ingress.png"><img src="docs/screenshots/app-login-via-ingress.png" alt="Through the EKS Ingress load balancer" width="420"></a><br><sub><b>Through the EKS Ingress load balancer</b></sub></td>
</tr>
</table>

#### Tests and containers

<table>
<tr>
<td valign="top" width="50%"><a href="https://github.com/Avishkar74/StudAura/actions/runs/48621074539"><b>Backend tests on CI: 749 passed against PostgreSQL</b></a><br><sub>GitHub Actions, main at 3779448</sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/terminal-compose-up.png"><img src="docs/screenshots/terminal-compose-up.png" alt="docker compose up --build" width="100%"></a><br><sub><b>docker compose up --build</b></sub></td>
</tr>
</table>

#### CI/CD, registry and Git history

<table>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/github-actions-run.png"><img src="docs/screenshots/github-actions-run.png" alt="Green pipeline run on main" width="100%"></a><br><sub><b>Green pipeline run on main</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/github-actions-runs.png"><img src="docs/screenshots/github-actions-runs.png" alt="Recent CI runs" width="100%"></a><br><sub><b>Recent CI runs</b></sub></td>
</tr>
</table>

<table>
<tr>
<td valign="top" width="34%"><a href="docs/screenshots/ghcr-backend.png"><img src="docs/screenshots/ghcr-backend.png" alt="GHCR: studaura-backend, SHA tags" width="100%"></a><br><sub><b>GHCR: studaura-backend, SHA tags</b></sub></td>
<td valign="top" width="33%"><a href="docs/screenshots/ghcr-frontend.png"><img src="docs/screenshots/ghcr-frontend.png" alt="GHCR: studaura-frontend, SHA tags" width="100%"></a><br><sub><b>GHCR: studaura-frontend, SHA tags</b></sub></td>
<td valign="top" width="33%"><a href="docs/screenshots/commit-history.png"><img src="docs/screenshots/commit-history.png" alt="Commit history" width="100%"></a><br><sub><b>Commit history</b></sub></td>
</tr>
</table>

#### Security: Trivy

<table>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/github-trivy-gate.png"><img src="docs/screenshots/github-trivy-gate.png" alt="Trivy step: image, severity HIGH,CRITICAL, ignore-unfixed" width="100%"></a><br><sub><b>Trivy step: image, severity HIGH,CRITICAL, ignore-unfixed</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/github-trivy-run.png"><img src="docs/screenshots/github-trivy-run.png" alt="Scan running against the pushed image" width="100%"></a><br><sub><b>Scan running against the pushed image</b></sub></td>
</tr>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/trivy-report-backend.png"><img src="docs/screenshots/trivy-report-backend.png" alt="Backend report: 0 vulnerabilities" width="100%"></a><br><sub><b>Backend report: 0 vulnerabilities</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/trivy-report-frontend.png"><img src="docs/screenshots/trivy-report-frontend.png" alt="Frontend report: 0 vulnerabilities" width="100%"></a><br><sub><b>Frontend report: 0 vulnerabilities</b></sub></td>
</tr>
</table>

#### Infrastructure: Terraform on AWS (Sydney)

<table>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/aws-vpc.png"><img src="docs/screenshots/aws-vpc.png" alt="VPC resource map: 2 public + 2 private subnets" width="100%"></a><br><sub><b>VPC resource map: 2 public + 2 private subnets</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/aws-subnets.png"><img src="docs/screenshots/aws-subnets.png" alt="Subnets in two availability zones" width="100%"></a><br><sub><b>Subnets in two availability zones</b></sub></td>
</tr>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/aws-eks-cluster.png"><img src="docs/screenshots/aws-eks-cluster.png" alt="EKS cluster studaura-demo" width="100%"></a><br><sub><b>EKS cluster studaura-demo</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/aws-eks-nodegroup.png"><img src="docs/screenshots/aws-eks-nodegroup.png" alt="Node group: 2 x c7i-flex.large, Ready" width="100%"></a><br><sub><b>Node group: 2 x c7i-flex.large, Ready</b></sub></td>
</tr>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/terraform-plan.png"><img src="docs/screenshots/terraform-plan.png" alt="terraform plan: 35 to add" width="100%"></a><br><sub><b>terraform plan: 35 to add</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/terraform-destroy.png"><img src="docs/screenshots/terraform-destroy.png" alt="terraform destroy: 35 destroyed" width="100%"></a><br><sub><b>terraform destroy: 35 destroyed</b></sub></td>
</tr>
</table>

#### Kubernetes and GitOps (ArgoCD)

<table>
<tr>
<td valign="top" width="50%" rowspan="2"><a href="docs/screenshots/terminal-kubectl.png"><img src="docs/screenshots/terminal-kubectl.png" alt="kubectl get pods,svc,ingress -n studaura" width="100%"></a><br><sub><b>kubectl get pods,svc,ingress -n studaura</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/terminal-helm.png"><img src="docs/screenshots/terminal-helm.png" alt="helm list -A" width="100%"></a><br><sub><b>helm list -A</b></sub></td>
</tr>
<tr>
<td valign="top"><a href="docs/screenshots/terminal-argocd-app.png"><img src="docs/screenshots/terminal-argocd-app.png" alt="ArgoCD application: Synced, Healthy" width="100%"></a><br><sub><b>ArgoCD application: Synced, Healthy</b></sub></td>
</tr>
</table>

<table>
<tr>
<td valign="top" width="34%"><a href="docs/screenshots/argocd-applications.png"><img src="docs/screenshots/argocd-applications.png" alt="ArgoCD applications" width="100%"></a><br><sub><b>ArgoCD applications</b></sub></td>
<td valign="top" width="33%"><a href="docs/screenshots/argocd-application.png"><img src="docs/screenshots/argocd-application.png" alt="Resource tree" width="100%"></a><br><sub><b>Resource tree</b></sub></td>
<td valign="top" width="33%"><a href="docs/screenshots/argocd-details.png"><img src="docs/screenshots/argocd-details.png" alt="Source: deploy branch" width="100%"></a><br><sub><b>Source: deploy branch</b></sub></td>
</tr>
</table>

#### Observability: Prometheus and Grafana

<table>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/prometheus-targets.png"><img src="docs/screenshots/prometheus-targets.png" alt="Targets: 2 of 2 UP" width="100%"></a><br><sub><b>Targets: 2 of 2 UP</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/prometheus-http-requests.png"><img src="docs/screenshots/prometheus-http-requests.png" alt="Live request rate by status class" width="100%"></a><br><sub><b>Live request rate by status class</b></sub></td>
</tr>
<tr>
<td valign="top" width="50%"><a href="docs/screenshots/backend-metrics.png"><img src="docs/screenshots/backend-metrics.png" alt="/metrics in the browser" width="100%"></a><br><sub><b>/metrics in the browser</b></sub></td>
<td valign="top" width="50%"><a href="docs/screenshots/terminal-metrics.png"><img src="docs/screenshots/terminal-metrics.png" alt="/metrics with curl" width="100%"></a><br><sub><b>/metrics with curl</b></sub></td>
</tr>
</table>

<table>
<tr>
<td valign="top"><a href="docs/screenshots/grafana-dashboard.png"><img src="docs/screenshots/grafana-dashboard.png" alt="Grafana dashboard StudAura: pods up, request rate, database, latency by route" width="100%"></a><br><sub><b>Grafana dashboard StudAura: pods up, request rate, database, latency by route</b></sub></td>
</tr>
</table>

The Grafana dashboard source is
[`helm/studaura/dashboards/studaura.json`](helm/studaura/dashboards/studaura.json): pods up,
requests per second, 5xx ratio, database reachable, status classes, p95 latency by route, requests
by route and business events.

## Known issues and limitations

* **HTTP only.** The Ingress serves plain HTTP on the load balancer's DNS name; there is no
  domain or certificate. Supabase accepts an `http://` site URL, but a production setup would add
  cert-manager and a domain.
* **Region latency.** The database is a Supabase project in Mumbai; the cluster runs in Sydney, so
  every query pays about 260 ms. The backend tolerates it (a longer readiness timeout and a pool
  warm-up) but pages are slower than they would be next to the database.
* **Prometheus data is ephemeral.** No persistent volumes are configured, so metrics are lost
  when the Prometheus pod moves; Grafana dashboards are provisioned from Git and survive.
* **No automatic rollback of data.** Rollbacks restore the previous image; Alembic migrations are
  forward-only.
* **Supabase free tier** limits sign-up e-mails; confirmation can be turned off for a demo.
* **No live deployment.** To keep AWS costs down the cluster was destroyed after the evidence was
  captured; the Terraform and Helm steps above recreate it in about 30 minutes.
* The signed-in E2E specs need a test account and are skipped in CI.

## Environment variables

See [`.env.example`](.env.example). Secrets (`SUPABASE_JWT_SECRET`, `DATABASE_URL`,
`YOUTUBE_DATA_API_KEY`) are backend-only and must never reach the frontend bundle or Git.
