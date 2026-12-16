# FreshMart Supermarket Management System

Full-stack containerized management platform for **FreshMart** across its three Kigali branches (`KGL-DTN` Downtown, `KGL-KMT` Kigali Heights, `KGL-KMR` Kimironko), supporting:

- **Point of Sale (POS)** — cashier checkout, MTN MoMo / Cash / Card payments, automatic stock deduction, receipt generation
- **Inventory Control** — per-branch stock levels, low-stock alerts, product catalog creation, stock adjustments
- **Supplier Ordering** — supplier directory, purchase order creation, one-click receiving that replenishes branch inventory
- **Customer Loyalty** — loyalty code enrollment, points earning (`1 pt / 1,000 RWF`), point redemption (`50 RWF / pt`), Bronze/Silver/Gold tiers
- **Daily Sales Reporting** — real-time daily revenue, transactions, loyalty discounts, branch breakdown, and top-selling products

---

## Architecture

| Component | Technology | Port |
| --- | --- | --- |
| Web Front End | React 18 + Vite + Nginx (unprivileged) | `8080` |
| REST API Back End | Python 3.12 + FastAPI + SQLAlchemy | `8000` |
| Database | PostgreSQL 16 (`postgres:16-alpine`) | `5432` |

---

## Task Implementation Map

### 1. Build and run FreshMart with Docker
- Backend multi-stage image: [`backend/Dockerfile`](backend/Dockerfile)
- Frontend multi-stage image: [`frontend/Dockerfile`](frontend/Dockerfile)
```bash
docker build -t freshmart-api:1.0.0 ./backend
docker build -t freshmart-web:1.0.0 ./frontend
```

### 2. Orchestrate the multi-container application with Docker Compose
- Definition: [`compose.yaml`](compose.yaml) & [`database/init.sql`](database/init.sql)
```bash
docker compose up -d --build
# Web UI: http://localhost:8080
# API Docs: http://localhost:8000/docs
```

### 3. Configure a declarative Jenkins pipeline (build stage)
- Pipeline file: [`Jenkinsfile`](Jenkinsfile)
- Includes parallel `Build Backend` and `Build Frontend` stages plus `Build Docker Images`.

### 4. Automate unit and integration tests in the pipeline
- Backend unit tests (`pytest -m unit`): [`backend/tests/test_unit.py`](backend/tests/test_unit.py)
- Backend integration tests (`pytest -m integration`): [`backend/tests/test_integration.py`](backend/tests/test_integration.py)
- Frontend unit tests (`npm test`): [`frontend/src/__tests__/utils.test.js`](frontend/src/__tests__/utils.test.js)
- Integrated into `Jenkinsfile` (`Unit Tests` and `Integration Tests` stages with ephemeral PostgreSQL 16 container & JUnit XML reporting).

### 5. Integrate Static Application Security Testing (SAST)
- Python SAST & security linting: `bandit` and `ruff` configured in [`backend/pyproject.toml`](backend/pyproject.toml)
- Cross-language SAST rules: [`/.semgrep.yml`](.semgrep.yml) + OWASP Top 10 ruleset
- SonarQube metadata: [`sonar-project.properties`](sonar-project.properties)
- Executed in both [`Jenkinsfile`](Jenkinsfile) (`SAST Security Scan` stage) and [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

### 6. Automate releases with GitHub Actions
- CI workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)
- Release workflow: [`.github/workflows/release.yml`](.github/workflows/release.yml) — triggers on `v*.*.*` tags or manual dispatch, gates on tests + SAST, pushes versioned images to GHCR, packages the Helm chart, and creates a GitHub Release.

### 7. Automate deployment with Jenkins to the system
- Automated `Deploy to System` stage in [`Jenkinsfile`](Jenkinsfile) supporting `compose`, `kubernetes`, and `helm` targets.
- Zero-downtime-oriented Compose deploy scripts: [`scripts/deploy-compose.sh`](scripts/deploy-compose.sh) & [`scripts/deploy-compose.ps1`](scripts/deploy-compose.ps1).

### 8. Deploy FreshMart to a local Kubernetes cluster (Minikube)
- Kubernetes manifests: [`k8s/`](k8s) (Namespace, ConfigMap/Secret, PostgreSQL PVC + Deployment + Service, API & Web Deployments with `RollingUpdate` `maxUnavailable: 0` + readiness/liveness probes, Ingress).
- Deployment scripts: [`scripts/minikube-deploy.sh`](scripts/minikube-deploy.sh) & [`scripts/minikube-deploy.ps1`](scripts/minikube-deploy.ps1).

### 9. Package and deploy with Helm charts
- Helm chart: [`helm/freshmart/`](helm/freshmart) (`Chart.yaml`, `values.yaml`, `values-dev.yaml`, `values-prod.yaml`, templates, and `helm test` hook).
- Packaging & deployment scripts: [`scripts/helm-deploy.sh`](scripts/helm-deploy.sh) & [`scripts/helm-deploy.ps1`](scripts/helm-deploy.ps1).

<!-- Trigger CD test -->
