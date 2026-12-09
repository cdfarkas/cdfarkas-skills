# 1. Tenancy model

Status: accepted

## Decision

The unit of ownership is the organization: every task and comment belongs to one organization.
We use a pool model: shared tables with an `org_id` column on every tenant-owned table.
Isolation is enforced by PostgreSQL row level security, with one policy per table on `org_id`.
The current organization is set per request with `SET app.org_id`.

## Consequences

Cross-organization reports are out of scope.
