# Unit of Work Plan — Authentication REST API

**Scope note**: This is a single-service monolith (per Application Design and requirements.md: "self-contained authentication service", no external integrations, no UI, no multi-package coordination). Per the AI-DLC definition, "for monoliths, the single unit represents the entire application with logical modules." This plan therefore decomposes the system into **exactly one unit**, with the `auth` package (defined in Application Design) as its internal logical module.

## Execution Checklist

- [x] Step 1: Confirm unit naming (this document — clarifying question) — `auth-api`
- [x] Step 2: Generate `unit-of-work.md` — unit definition, responsibilities, code organization strategy
- [x] Step 3: Generate `unit-of-work-dependency.md` — dependency matrix (trivial — single unit, no external units)
- [x] Step 4: Generate `unit-of-work-story-map.md` — map all 7 stories (US-1..US-7) to the unit
- [x] Step 5: Validate unit boundaries and dependencies
- [x] Step 6: Present completion message and request approval

## Category Assessment (why most categories need no question here)

- **Story Grouping**: Trivial — with exactly one unit, all 7 stories (US-1..US-7) map to it. No grouping decision needed.
- **Dependencies**: N/A — requirements.md explicitly states "no external integrations, no UI"; there are no other units or services for this unit to depend on or be depended upon by.
- **Team Alignment**: N/A — single-developer/local-dev scope (per NFR-4, no deployment pipeline); no multi-team ownership boundaries to negotiate.
- **Technical Considerations**: N/A — single unit, no differing scalability/deployment requirements across units to reconcile.
- **Business Domain**: Trivial — one bounded context (authentication) for the entire scope.
- **Code Organization**: Already addressed in Application Design (`application-design.md` directory structure); this category is explicitly "Greenfield multi-unit only" per the rules, and does not apply to a single-unit system.

## Clarifying Question

### Question 1 — Unit Naming

What should this single unit be named (used consistently in unit-of-work docs and as the Construction-phase directory/package identity)?

A) `auth-api` (matches the Jira Epic name `auth-ixora`'s subject and is the working name used so far)

B) `authentication-service`

C) Other (please describe after [Answer]: tag below)

[Answer]: A

---

**Instructions**: Please fill in the letter choice after the `[Answer]:` tag. Let me know when you're done.
