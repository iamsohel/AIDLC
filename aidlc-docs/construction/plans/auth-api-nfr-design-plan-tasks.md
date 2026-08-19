# NFR Design Plan — Tasks CRUD (unit: auth-api)

## Plan Steps

- [x] Generate `nfr-design-patterns.md` additions — validation placement pattern, exception/HTTP-status mapping
- [x] Generate `logical-components.md` additions — no new index (carried from NFR Requirements Q1=B), Task domain exceptions (extending the existing shared exception module)
- [x] Validate against `nfr-requirements.md` (this increment's additions) and `functional-design/` (BR-29..BR-35)

## No New Questions This Stage

The one mechanism-level decision worth making explicit — where date-range re-validation lives for `PATCH` (a partial update) — was already implied by `business-logic-model.md` Workflow 14 and doesn't have a real alternative: a pure Pydantic field/model validator on `TaskUpdateRequest` cannot correctly check `end_date >= start_date` for a partial update, because it has no visibility into whichever of the two dates *isn't* present in that particular request. Only `TaskService.update` — which fetches the existing task first — can merge the incoming partial fields with the existing record and validate the resulting pair. This stage formalizes that as a design pattern (single validation home in `TaskService`, used identically by both `create` and `update`) rather than asking a question with only one workable answer.
