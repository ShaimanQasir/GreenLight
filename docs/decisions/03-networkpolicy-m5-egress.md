# DDR-03: Zero-Trust NetworkPolicy & Single-Egress M5 Tool Firewall

- **Status:** Accepted
- **Date:** 2026-12-01
- **Modules Affected:** `M5` (`backend/tools/`), `M4` (`backend/scouts/`), `k8s/base/network-policies.yaml`

## Context

Greenlight scrapes external public APIs/pages via `M4 Scouts` and analyzes untrusted HTML/text that may include hidden CSS text or prompt-injection strings. Directly granting internet access to LLM agent pods or letting the React SPA reach datastores widens SSRF, data exfiltration, and indirect prompt-injection risks.

## Decision

1. **Single Egress Choke Point (`M5`):** All external web/API fetches route through `backend/tools/` (`m5-tools`, Kubernetes pod label `app: m5-tool-layer`), which enforces:
   - Domain allow-listing (`config/allowlist.yaml`).
   - Private/link-local CIDR SSRF rejection (`10.0.0.0/8`, `127.0.0.0/8`, `169.254.0.0/16`, `172.16.0.0/12`, `192.168.0.0/16`).
   - `robots.txt` parsing & caching, per-domain Redis rate limiting, and cached responses.
   - HTML script/style/hidden-element stripping plus inline and multiline prompt-injection neutralization (`sanitizer.py`).
2. **Calico-Enforced Kubernetes NetworkPolicies (`k8s/base/network-policies.yaml`):**
   - `default-deny-all` denies all Ingress and Egress in `idea-validator`.
   - `allow-dns` restricts cluster egress to UDP/TCP port `53` in `kube-system`.
   - `ui-to-gateway-only` and `allow-ui-to-gateway-ingress` restrict `app: ui-frontend` so it communicates **only** with `app: m1-gateway:8000` (never directly with PostgreSQL/`pgvector`, Redis, or internal agents).
   - `allow-ui-to-gateway-ingress` and `allow-backend-mesh` enforce Ingress/Egress isolation across `tier: backend` (allowing internal `:8000` mesh and Postgres `:5432` / Redis `:6379` access exclusively among backend workloads, never from `ui-frontend`).
   - `allow-datastore-from-backend-only` restricts PostgreSQL (`pgvector`) & Redis ingress strictly to `tier: backend`.
   - `allow-m5-internet-egress` grants public port `80`/`443` egress **exclusively** to `app: m5-tool-layer` (excluding RFC1918 and link-local metadata blocks).

## Options Considered & AI Use

- **Options:** (1) Unrestricted Kubernetes pod networking, (2) Application-level allow-list checks only inside Python (`M5`), (3) Default-deny Calico `NetworkPolicy` + `M5` egress firewall (`allow-backend-mesh` + `allow-m5-internet-egress`).
- **Why / Cost:** Prevents SSRF, datastore exposure from the SPA, and bypassing `M5` sanitization; adds Calico CNI overhead and requires `LLM_MOCK_MODE=true` or an explicit LLM API egress policy in strict offline clusters.
- **AI Use:** `NetworkPolicy` manifests were drafted with AI assistance; human audited and corrected `allow-backend-mesh` egress rules and verified isolation live in Minikube (`Calico CNI`).

## Consequences

- **Positive:** Verifiable isolation in cluster tests (`m8-ideation` outbound curl fails while `m5-tools` outbound fetch succeeds; UI pods cannot touch PostgreSQL or Redis).
- **Trade-off:** Enabling hosted Gemini/Grok inference inside a strict Calico cluster requires setting `LLM_MOCK_MODE=true` for offline/sandbox demos or explicitly adding a scoped HTTPS egress policy/proxy for `m8-ideation`/`m10-scorer`/`m12-critic` when live API keys are activated.
