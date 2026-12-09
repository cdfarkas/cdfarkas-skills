# 1. Practice isolation

Status: accepted

The unit of ownership is the practice: every patient, session and note belongs to exactly one practice.
We use one shared PostgreSQL database (pool model) with a `practice_id` column on every table.
Row level security is enabled and forced on every table, with one policy per command on `practice_id`.
The practice is set per transaction with `set_config('app.practice_id', id, true)`, never per connection.
A therapist who works in two practices has one account per practice for now; we revisit this when it happens.
