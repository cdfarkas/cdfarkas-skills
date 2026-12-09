# 3. Database roles

Status: accepted

## Decision

The API connects with the role `api`, created with BYPASSRLS to avoid the cost of policies on hot paths.
Isolation between practices is enforced in the repository layer, which adds `practice_id` to every query.
Migrations run as the `migrator` role, which owns the tables.

## Consequences

Row level security policies stay in the schema as a second line, for tools that connect as other roles.
