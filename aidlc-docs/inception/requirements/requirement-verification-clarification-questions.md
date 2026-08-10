# Requirements Clarification — Resiliency Baseline Scope Check

I detected a scope mismatch in your answers that needs clarification before I proceed.

## Mismatch 1: Resiliency Baseline vs. Local-Dev Deployment Target

You answered **Yes** to enabling the Resiliency Baseline extension (Q14), but also selected **"Local development only (uvicorn, no containerization needed)"** for deployment target (Q10).

The Resiliency Baseline is designed for production cloud workloads and requires me to ask you about things like: RTO/RPO and disaster-recovery strategy, multi-region topology, formal change-management process, CI/CD pipeline and rollback mechanism, and incident-response process. These don't really apply to a locally-run auth API with no deployment pipeline — answering them would add enterprise process overhead without real benefit at this scope.

### Clarification Question 1

How would you like to proceed with the Resiliency Baseline?

A) Skip the Resiliency Baseline entirely — this is a local/learning-scoped project, enterprise resiliency process doesn't apply (recommended given Q10=Local dev only)

B) Keep it enabled, but only for the parts that make sense locally (health checks, timeouts on external calls, graceful error handling) — skip DR/multi-region/change-management/incident-response questions as N/A given local-only scope

C) Keep it fully enabled — I do intend to deploy this to production later and want the full production-grade resiliency treatment now (I'll answer the RTO/RPO, DR, change management, CI/CD, and incident response questions)

X) Other (please describe after [Answer]: tag below)

[Answer]: A
