# Meterly

Meterly is a REST API for small B2B SaaS teams that need to track customer usage and monthly limits. It records usage events, counts identical retries only once, returns the events behind a monthly total and reports the remaining quota. Invoicing and payments are outside the scope of the project.

## Project and checkpoints

Individual coursework for the HSE Research and Development Seminar in Industrial Programming. Author: Valentina Domozhakova. The project is AI-assisted.

| Checkpoint | Tag / source commit | Result |
|---|---|---|
| CP1 — Requirements | [cp1](https://github.com/domozhakova-valentina/Meterly/tree/cp1), `28dd973533e10420ae1407c3bf4f5642084d42e4` | [Product brief](docs/product/brief.md), [USM](docs/requirements/usm.md), [stories](docs/requirements/stories.md), [NFRs](docs/requirements/nfr.md), [backlog](docs/requirements/backlog.md) |
| CP2 — Architecture and skeleton | `4151579d73a7a4531474b72a1e6af8cde31bdbef` | [Architecture](docs/architecture/architecture.md), [API](docs/api/api.md), [local test results](docs/quality/cp2-results.json), [JUnit](docs/quality/cp2-junit.xml). No CP2 tag is recorded. |
| CP3 — MVP and quality | [cp3](https://github.com/domozhakova-valentina/Meterly/tree/cp3), `3e7d762ee232196fe0fda0509147343469144216` | Six MVP stories, [CI and published image](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552), [test deployment evidence](#delivery-record) |
| CP4 — Release candidate | [Deployed build](#delivery-record), `9295cf477d6d3ec5e9e97008a7e4553ed92a18cd` | [CI](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206), [deployment](https://github.com/domozhakova-valentina/Meterly-deploy/actions/runs/51943056174), [quality report](docs/quality/report.md), [acceptance protocol](docs/acceptance/psi.md), [runbook](docs/operations/runbook.md), [demo](docs/defense/demo.md), [release notes](CHANGELOG.md) |

The [release acceptance record](docs/quality/report.md#release-acceptance-status) lists the checks for the candidate.

## Delivery record

The CP4 candidate passed CI and the deployment smoke test on `meterly-test`. The deployment log is in the private Meterly-deploy repository. [CI artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/50971427206/artifacts/17511446109) · [Deployment record](docs/quality/report.md#candidate-deployment)

```text
ghcr.io/domozhakova-valentina/meterly@sha256:70bd2a5558329f97369950e83c24d172eb814ca94a16ada3791e81cfc50d087e
```

The 22 December load and recovery tests used this earlier CP3 image:

```text
ghcr.io/domozhakova-valentina/meterly@sha256:db918db825967f24d4f367ef60981631bda1ebd127d6097b20e377ab95ba2840
```

It was published from `main` at the CP3 SHA above. [CI artifact](https://github.com/domozhakova-valentina/Meterly/actions/runs/49001987552/artifacts/16627904777) · [CP3 tag checks](https://github.com/domozhakova-valentina/Meterly/actions/runs/49004588268).

## Run locally

Requirements are Docker with Compose 2.24.4 or newer and Python 3.12. Run these PowerShell commands from the repository root.

```powershell
python -c "import secrets; from pathlib import Path; p=Path('.env'); p.write_text('POSTGRES_PASSWORD='+secrets.token_hex(32)+'\n') if not p.exists() else None"
docker compose up --build -d --wait
python src/meterly/demo_keys.py
docker compose run --rm seed
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

The API uses port 8000 on localhost. PostgreSQL runs inside the Compose network and uses a named volume. Expect `ok` and `ready`. The seed creates two workspaces for testing access rights. Their keys are in the ignored file `.local/demo-keys.json`.

Open [Swagger UI](http://127.0.0.1:8000/docs), or run the full smoke test.

```powershell
$env:METERLY_API_KEY = (Get-Content .local/demo-keys.json | ConvertFrom-Json).workspace_a
python scripts/smoke_api.py --full
Remove-Item Env:METERLY_API_KEY
```

The script registers fresh entities, checks event retries and reports quota status below, at and above the limit.

Stop with `docker compose down`. The database volume and local demo keys can be reused on the next startup. For troubleshooting, refer to the [runbook](docs/operations/runbook.md).

## Documentation

| Topic | Documents |
|---|---|
| Product and requirements | [Brief](docs/product/brief.md), [USM](docs/requirements/usm.md), [stories](docs/requirements/stories.md), [NFRs](docs/requirements/nfr.md), [backlog](docs/requirements/backlog.md) |
| Design | [Architecture and ADRs](docs/architecture/architecture.md), [OpenAPI contract](api/openapi.yaml), [API examples](docs/api/api.md) |
| Verification | [Test commands](docs/quality/test-strategy.md), [load test](docs/quality/load-test.md), [quality report](docs/quality/report.md), [traceability](docs/requirements/traceability.md), [PSI](docs/acceptance/psi.md) |
| Delivery and presentation | [CI](.github/workflows/ci.yml), [runbook](docs/operations/runbook.md), [demo](docs/defense/demo.md), [changelog](CHANGELOG.md) |

## Individual contribution

| Artifact / PR | Responsibility and contribution | Verification |
|---|---|---|
| Product brief and requirements | Valentina — problem research, MVP and acceptance criteria | [Requirements traceability](docs/requirements/traceability.md) |
| Architecture and initial API | Valentina — database schema, REST contract, authentication and event handling | [CP2 evidence](docs/quality/cp2-results.json) |
| [MVP PR #2](https://github.com/domozhakova-valentina/Meterly/pull/2) | Valentina — registry, quotas, tests and CI/CD | [CI results](docs/quality/report.md) |
| [Documentation PR #3](https://github.com/domozhakova-valentina/Meterly/pull/3) and CP4 checks | Valentina — acceptance documents, load and recovery tests, delivery evidence | [PSI](docs/acceptance/psi.md) and [quality report](docs/quality/report.md) |
