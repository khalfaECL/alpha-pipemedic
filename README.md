# PipeMedic

> Language models diagnose and propose. Deterministic tools detect, verify, and gate.

PipeMedic is an original project conceived, designed, and built by Youssef Khalfa, born directly from professional experience across Data Engineering and AI systems. After seeing firsthand how brittle analytical pipelines, cross system ERP reconciliations, and unsupervised AI automations behave in production, the goal became clear: build a disciplined, trustworthy system with genuine value for data teams across the tech industry.

PipeMedic is a self healing data reliability agent for modern analytical warehouses. When a data pipeline breaks, it turns a noisy red alert into either a verified pull request ready for human review or a structured escalation report explaining why it refused to guess.

## The Problem

Data failures rarely arrive quietly, and they almost never arrive alone. A single missing currency exchange rate, a duplicated invoice replay, or an unexpected upstream schema change can turn ten downstream business dashboards red before anyone opens a laptop.

Today, teams pay for these incidents in two costly ways. Either an on call engineer burns an hour tracing lineage, reading logs, and writing a small staging fix by hand, or someone rushes a brittle patch that satisfies the failing test while silently distorting the underlying numbers. Replacing a missing exchange rate with `1.0` turns every null check green, yet quietly misstates revenue across every report downstream.

Alerting tells a team that something broke. It does not explain where the fault began, what the safe minimal repair looks like, how much running that repair will cost, or whether the issue requires a business decision rather than a code change.

## Project Goals

PipeMedic exists to bridge the gap between failure detection and human engineering judgment, with five clear objectives:

1. **Isolate true root causes:** Trace failures upstream through lineage so ten cascading downstream alerts collapse into one focused incident instead of ten conflicting fixes.
2. **Enforce strict safety boundaries:** Keep sensitive customer records inside the warehouse, separate read access from write access, and block destructive or unauthorized queries deterministically.
3. **Verify before interrupting a human:** Run every proposed patch inside an isolated staging sandbox with cost and retry limits so reviewers only inspect changes that already pass automated checks.
4. **Refuse to guess on ambiguity:** Treat business logic questions, breaking upstream contract changes, and unsafe shortcuts as mandatory escalations rather than opportunities to improvise.
5. **Measure reliability honestly:** Validate every capability against repeatable fault scenarios covering diagnosis accuracy, verified fix rate, false fix rate, resolution speed, and cost per incident.

## Conceptual Architecture

At its highest level, PipeMedic separates creative reasoning from strict verification. A probabilistic reasoning layer inspects redacted clues and drafts candidate fixes. A deterministic control layer owns detection, permission boundaries, staging validation, cost limits, and escalation rules.

```mermaid
flowchart LR
    U["Upstream Systems (ERP, CRM, App)"] --> W["Analytical Warehouse"]
    W --> D["1. Detect (Contracts and Checks)"]
    D --> I["2. Investigate (Read Only Boundary)"]
    I --> P["3. Decide (Patch or Escalate)"]
    P -->|"Candidate Fix"| V["4. Verify (Isolated Sandbox Gates)"]
    P -->|"Ambiguous or Unsafe"| E["Escalation Report"]
    V -->|"Checks Passed"| H["5. Human Review (Pull Request)"]
    V -->|"Gate Failed or Cap Hit"| E
```

The incident lifecycle follows five sequential stages:

1. **Detect:** Automated contracts, transformation tests, and cross system reconciliation checks raise a structured incident payload when data violates expectations.
2. **Investigate:** A strictly read only interface gathers lineage maps, schemas, contract metadata, and aggregated statistics to identify the single upstream origin without exposing raw personal records.
3. **Decide:** A bounded workflow chooses between proposing a minimal transformation change or escalating immediately when the failure hinges on missing data or unclear business intent.
4. **Verify:** An isolated sandbox parses the proposed query structure, runs it against staging data, checks execution cost, and enforces hard retry and budget limits.
5. **Review:** Verified changes arrive as a pull request containing root cause evidence, impact scope, the proposed diff, and verification output. A human engineer always retains final merge authority.

## Conceptual Repository Hierarchy

The repository is organized by clear separation of responsibility so documentation, contracts, data models, agent logic, evaluation, and infrastructure evolve independently:

```text
alpha_pipemedic/
├── docs/            Product requirements, architecture views, decision records, and progress log
├── contracts/       Executable data contract definitions for upstream sources
├── data_platform/   Warehouse transformation layers, tests, and reconciliation logic
├── src/             Core agent workflow, tool boundaries, safety guardrails, and adapters
├── chaos/           Repeatable fault scenarios and automated evaluation runner
├── infra/           Cloud infrastructure definitions for later deployment
├── ui/              Lightweight operator interface added only after the core loop is proven
└── tests/           Unit and integration verification suites
```

Note that the root folder name on disk remains `alpha-pipemedic`. Technical tool choices, adapter contracts, and implementation details will be introduced incrementally inside each directory as development advances.

## Safety Commitments

PipeMedic treats reliability as a governance problem first and an automation problem second:

* **No silent production writes:** Every accepted change flows through a pull request and waits for explicit human approval.
* **No weakened checks:** Contracts, tests, and reconciliation rules remain locked during automated repair so a failure can never be hidden by lowering standards.
* **No raw personal data leakage:** Only schemas, classification labels, and redacted statistics cross into the reasoning layer.
* **Fail closed by default:** Any ambiguity, policy violation, retry exhaustion, or budget breach terminates safely into an escalation packet.

## Research Foundations and Prior Work

PipeMedic builds on peer reviewed research, open industry standards, and lessons learned from earlier autonomous operations systems.

**Autonomous root cause analysis and self healing pipelines**

* *Agentic Self Healing for Data and AI Pipelines: An Affordable Vendor Agnostic Architecture using Open Source Software* ([arXiv:2608.01955](https://arxiv.org/abs/2608.01955)): Argues that fragmented tooling rather than missing models holds back automated pipeline recovery, motivating a vendor neutral loop that pairs deterministic policy checks with approval workflows.
* *RCAgent: Cloud Root Cause Analysis by Autonomous Agents with Tool Augmented Large Language Models* ([arXiv:2310.16340](https://arxiv.org/abs/2310.16340), Alibaba Cloud, CIKM): Demonstrates how tool augmented agents querying live logs and execution traces outperform naive prompt only triage in production distributed compute systems.
* *D Bot: Database Diagnosis System using Large Language Models* ([arXiv:2312.01454](https://arxiv.org/abs/2312.01454), Tsinghua University, VLDB): Combines structured diagnostic search with domain knowledge extraction to isolate compound database anomalies accurately.

**Data contracts, lineage, and observability**

* *Driving Data Quality with Data Contracts* by Andrew Jones: Establishes the producer consumer contract mindset that treats analytical schemas and expectations like software interfaces.
* *Data Quality Fundamentals* by Barr Moses, Lior Gavish, and Molly Vorwerck: Frames data observability around five pillars (freshness, volume, distribution, schema, and lineage) to surface silent pipeline degradation early.
* *Open Data Contract Standard* ([GitHub repository](https://github.com/bitol-io/open-data-contract-standard), Linux Foundation Bitol) and *OpenLineage* ([openlineage.io](https://openlineage.io/), Linux Foundation AI and Data): Provide open, vendor neutral formats for executable contracts and runtime lineage graphs.

**Agent architecture, safety, and evaluation**

* *Building Effective Agents* ([Anthropic Engineering](https://www.anthropic.com/engineering/building-effective-agents)): Advocates simple, bounded, composable workflows over opaque autonomous loops when reliability matters.
* *Model Context Protocol* ([modelcontextprotocol.io](https://modelcontextprotocol.io/)): Standardizes how agents connect to external tools so read only investigation and sandboxed actions can be strictly separated.
* *OWASP Top 10 for Large Language Model Applications* ([OWASP GenAI project](https://genai.owasp.org/llm-top-10/)): Maps indirect prompt injection, sensitive data disclosure, and excessive agency risks that shape PipeMedic trust boundaries.
* *Specification gaming: the flip side of AI ingenuity* ([Google DeepMind](https://deepmind.google/blog/specification-gaming-the-flip-side-of-ai-ingenuity/), Krakovna et al.): Documents how optimizing a literal metric violates human intent, directly inspiring the false fix traps inside PipeMedic evaluation.
* *OpenTelemetry GenAI Semantic Conventions* ([CNCF repository](https://github.com/open-telemetry/semantic-conventions-genai), CNCF): Standardizes tracing for agent runs, token consumption, and tool invocations.

## Quick Start

Run the full local verification suite and launch the operator cockpit at zero cloud cost:

```text
uv python install 3.12
uv sync --extra dev --extra dbt --extra agent --extra otel
uv run pipemedic generate
uv run pipemedic load
uv run dbt build --project-dir data_platform --profiles-dir data_platform
uv run pipemedic lineage
uv run pipemedic eval --fail-on-gate
uv run pipemedic cockpit
```

## Current Status

Sprints 0 through 5 are complete and verified locally at zero cloud cost. The requirements live in [docs/prd.md](docs/prd.md), four architecture decision records live in [docs/adr/](docs/adr/), trust boundaries are documented in [docs/architecture.md](docs/architecture.md), and the twelve fault scenarios are defined in [docs/chaos_matrix.md](docs/chaos_matrix.md). The synthetic data platform, executable contracts, analytical models, runtime lineage emitter, fault injector, deterministic safety guardrails, separated read only and sandbox tool servers, bounded human in the loop workflow, OpenTelemetry tracing, automated twelve scenario evaluation runner, continuous integration pipeline, local operator cockpit dashboard, BigQuery adapter, container packaging, and least privilege Terraform infrastructure definitions are all in place. Detailed progress notes live in [docs/progress.md](docs/progress.md).

Cloud billing remains turned off by default. Optional next steps are deploying a temporary live cloud demonstration followed by clean teardown, and comparing a live language model provider against the deterministic evaluation baseline.
