# Multi-Service CI/CD Pipeline with Targeted ArgoCD Sync

## What This Is

A complete CI/CD pipeline setup for a microservices architecture with 13 services. The pipeline detects which services changed, builds and pushes only those images, updates only their K8s manifests, and triggers a **targeted ArgoCD sync** for only the changed resources — instead of syncing all 26+ resources at once.

## Pipeline Architecture

```
  Developer                GitLab                Jenkins                Nexus              ArgoCD              K3s Cluster
  ┌───────┐              ┌─────────┐          ┌──────────┐          ┌─────────┐       ┌──────────┐       ┌───────────────┐
  │  Push │ ──────────▶  │  Repo   │ ───────▶ │  Webhook │          │         │       │          │       │               │
  │ Code  │              │ (devops)│   trigger│  Build   │          │ Docker  │       │  Server  │       │  demo-app     │
  └───────┘              └─────────┘          │  Starts  │          │ Registry│       │          │       │  namespace    │
                                              └────┬─────┘          └─────────┘       └────┬─────┘       │               │
                                                    │                                      │              │  ┌─────────┐  │
                                                    ▼                                      │              │  │  web    │  │
                                         ┌────────────────────┐                        │              │  ├─────────┤  │
                                         │ STAGE 1: Checkout  │                        │              │  │  api    │  │
                                         │ Pull app repo code │                        │              │  ├─────────┤  │
                                         └────────┬───────────┘                        │              │  │ greeter │  │
                                                  │                                      │              │  ├─────────┤  │
                                                  ▼                                      │              │  │  auth   │  │
                                         ┌────────────────────┐                        │              │  ├─────────┤  │
                                         │ STAGE 2: Detect    │                        │              │  │ billing │  │
                                         │ Changed Services   │                        │              │  ├─────────┤  │
                                         │                    │                        │              │  │  cart   │  │
                                         │  git diff          │                        │              │  ├─────────┤  │
                                         │  prev..current     │                        │              │  │ catalog │  │
                                         │                    │                        │              │  ├─────────┤  │
                                         │  e.g: [auth, cart, │                        │              │  │  ...    │  │
                                         │       payment]     │                        │              │  ├─────────┤  │
                                         └────────┬───────────┘                        │              │  │  user   │  │
                                                  │                                      │              │  └─────────┘  │
                                                  ▼                                      │              └───────────────┘
                                         ┌────────────────────┐   push images           │                     ▲
                                         │ STAGE 3: Build &   │ ─────────────────────▶  │                     │
                                         │ Push Images        │                         │                     │
                                         │ (only changed)     │                         │                     │
                                         └────────┬───────────┘                         │                     │
                                                  │                                      │                     │
                                                  ▼                                      │                     │
                                         ┌────────────────────┐                        │                     │
                                         │ STAGE 4: Update    │  commit + push          │                     │
                                         │ K8s Manifests      │ ──────────────────────▶ │                     │
                                         │ (only changed)     │   back to GitLab        │                     │
                                         └────────┬───────────┘                         │                     │
                                                  │                                      │                     │
                                                  ▼                                      │                     │
                                         ┌───────────────────────────────────────────────────┐                 │
                                         │ STAGE 5: ArgoCD Sync Status                       │                 │
                                         │                                                   │                 │
                                         │  ┌─────────────────────────────────────────────┐  │                 │
                                         │  │  docker run --rm argocd-runner:latest       │  │                 │
                                         │  │                                             │  │                 │
                                         │  │  1. argocd app get --refresh                │ ─┼──────────────▶  │                 │
                                         │  │     (pull latest Git state)                 │  │   refresh        │                 │
                                         │  │                                             │  │                 │                 │
                                         │  │  2. argocd app sync demo-app                │  │                 │                 │
                                         │  │     --resource apps:Deployment:auth         │ ─┼──────────────▶  │   sync ONLY     │
                                         │  │     --resource :Service:auth                │  │   targeted       │   auth + cart   │
                                         │  │     --resource apps:Deployment:cart         │  │   sync           │   + payment     │
                                         │  │     --resource :Service:cart                │  │                 │   resources      │
                                         │  │     --resource apps:Deployment:payment      │  │                 │                 │
                                         │  │     --resource :Service:payment             │  │                 │                 │
                                         │  │                                             │  │                 │
                                         │  │  3. argocd app wait --sync --timeout 60     │  │                 │                 │
                                         │  │     (wait for each resource to sync)        │  │                 │                 │
                                         │  │                                             │  │                 │
                                         │  │  4. Report sync + health status per service │  │                 │                 │
                                         │  └─────────────────────────────────────────────┘  │                 │
                                         └───────────────────────────────────────────────────┘                 │
                                                                                                                 │
                                                                                                    ┌──────────┴──────────┐
                                                                                                    │  ArgoCD deploys     │
                                                                                                    │  only changed pods  │
                                                                                                    │                     │
                                                                                                    │  auth   ──▶ Updated │
                                                                                                    │  cart   ──▶ Updated │
                                                                                                    │  payment──▶ Updated │
                                                                                                    │  web    ──▶ Untouched│
                                                                                                    │  api    ──▶ Untouched│
                                                                                                    │  ...    ──▶ Untouched│
                                                                                                    └─────────────────────┘
```

### Before vs After

```
  BEFORE (Auto-Sync — All Resources)              AFTER (Targeted Sync — Only Changed)
  ===================================              ====================================

  Developer changes 1 service                     Developer changes 3 services
         │                                                │
         ▼                                                ▼
  Jenkins pushes manifest                Jenkins pushes manifest
         │                                                │
         ▼                                                ▼
  ArgoCD auto-sync triggers              Jenkins triggers targeted sync
         │                                                │
         ▼                                                ▼
  ┌─────────────────────────┐            ┌──────────────────────────────┐
  │  Syncs ALL 26+ resources │            │  Syncs only 6 resources:     │
  │                          │            │  apps:Deployment:auth        │
  │  web      ──▶ Synced     │            │  :Service:auth               │
  │  api      ──▶ Synced     │            │  apps:Deployment:cart        │
  │  greeter  ──▶ Synced     │            │  :Service:cart               │
  │  auth     ──▶ Synced     │            │  apps:Deployment:payment     │
  │  billing  ──▶ Synced     │            │  :Service:payment            │
  │  cart     ──▶ Synced     │            └──────────────────────────────┘
  │  catalog  ──▶ Synced     │                          │
  │  ...                    │                          ▼
  │  user     ──▶ Synced     │            ┌──────────────────────────────┐
  │  ingress  ──▶ Synced     │            │  Result: Fast, reliable,     │
  │  secret   ──▶ Synced     │            │  no server overload          │
  └─────────────────────────┘            └──────────────────────────────┘
         │
         ▼
  ┌─────────────────────────┐
  │  Server overwhelmed     │
  │  Sync hangs             │
  │  Manual intervention    │
  └─────────────────────────┘
```

## What This Represents

- **Application source code** for 13 mock microservices (Flask-based Python apps)
- **Kubernetes manifests** for all services (Deployments + Services)
- **Jenkins pipeline** with per-service change detection and targeted ArgoCD sync
- **ArgoCD Application** configured with manual sync (auto-sync disabled)
- **argocd-runner Docker image** with ArgoCD CLI, kubectl, and baked-in credentials

## What This Does NOT Represent

- This is **not a production-ready setup**. Credentials are baked into the Docker image for simplicity — in production, use runtime secret injection
- This is **not a security reference**. The argocd-config.yaml contains a live auth token and kubeconfig.yaml contains cluster credentials — these should never be committed to a real repo
- This is **not a microservices architecture reference**. The services are simple Flask apps returning JSON — they exist only to test the pipeline's multi-service change detection and sync logic
- This is **not an ArgoCD best practices guide**. A single Application managing 13+ services is intentionally suboptimal — the point is to show how to work around it with targeted syncs when splitting into per-service Applications isn't feasible
- This is **not a complete DevSecOps pipeline**. There are no security scanners, SAST/DAST, image signing, or compliance checks — this focuses specifically on the deployment/sync problem

## Structure

```
final-project/
├── Jenkinsfile              # Jenkins pipeline: detect changes → build → push → targeted sync
├── argocd-app.yaml          # ArgoCD Application manifest (auto-sync disabled)
├── argocd-runner/           # Docker image with ArgoCD CLI + baked credentials
│   ├── Dockerfile           # Alpine + argocd CLI + kubectl + kubeconfig + argocd config
│   ├── argocd-config.yaml   # Pre-authenticated ArgoCD config (DO NOT commit in real projects)
│   ├── kubeconfig.yaml      # K3s kubeconfig (DO NOT commit in real projects)
│   └── entrypoint.sh        # Optional entrypoint (unused in current pipeline)
├── k8s/                     # Kubernetes manifests for all 13 services
│   ├── namespace.yaml       # demo-app namespace + Nexus registry secret
│   ├── ingress.yaml         # Shared ingress for the demo app
│   ├── web.yaml             # web Deployment + Service
│   ├── api.yaml             # api Deployment + Service
│   ├── greeter.yaml         # greeter Deployment + Service
│   ├── auth.yaml            # auth Deployment + Service
│   ├── billing.yaml         # billing Deployment + Service
│   ├── cart.yaml            # cart Deployment + Service
│   ├── catalog.yaml         # catalog Deployment + Service
│   ├── notification.yaml    # notification Deployment + Service
│   ├── orders.yaml          # orders Deployment + Service
│   ├── payment.yaml         # payment Deployment + Service
│   ├── search.yaml          # search Deployment + Service
│   ├── shipping.yaml        # shipping Deployment + Service
│   └── user.yaml            # user Deployment + Service
└── src/                     # Application source code (13 services)
    ├── web/                 # Web frontend (calls API service)
    ├── api/                 # API service (calls greeter service)
    ├── greeter/             # Greeter service (returns greeting)
    ├── auth/                # Mock auth service
    ├── billing/             # Mock billing service
    ├── cart/                # Mock cart service
    ├── catalog/             # Mock catalog service
    ├── notification/        # Mock notification service
    ├── orders/              # Mock orders service
    ├── payment/             # Mock payment service
    ├── search/              # Mock search service
    ├── shipping/            # Mock shipping service
    └── user/                # Mock user service
```

## How the Pipeline Works

### 1. Detect Changed Services
Compares the current Git commit against the last built commit using `git diff`. Only services with changes under `src/<service>/` are flagged for build.

### 2. Build & Push Images
Builds Docker images only for changed services and pushes them to the Nexus registry.

### 3. Update K8s Manifests
Updates the image tag in `k8s/<service>.yaml` only for changed services, then commits and pushes to Git.

### 4. Targeted ArgoCD Sync
For each changed service, the pipeline runs:
- `argocd app get --refresh` — forces ArgoCD to pull latest Git state
- `argocd app sync --resource apps:Deployment:<svc> --resource :Service:<svc>` — syncs only that service's Deployment and Service
- `argocd app wait --resource apps:Deployment:<svc> --sync` — waits for the sync to complete
- Reports sync and health status for the changed service only

### The Problem This Solves

With a single ArgoCD Application managing 13+ services and auto-sync enabled, any manifest change triggers a full reconciliation of all resources. This overwhelms the ArgoCD server, causing sync operations to hang and requiring manual intervention.

By disabling auto-sync and triggering resource-specific syncs from Jenkins, only the changed resources are synced — typically 2-6 resources instead of 26+.

## Infrastructure Requirements

- **Jenkins** running in Kubernetes with Docker socket access
- **Nexus** as Docker registry
- **ArgoCD** managing the demo-app Application
- **GitLab** hosting the app and pipeline repos
- **K3s** (or any Kubernetes cluster)
