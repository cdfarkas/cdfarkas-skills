#!/usr/bin/env bash
# nightly, kept 90 days in the backup bucket
pg_dump "$DATABASE_URL" | gzip > "backup-$(date +%F).sql.gz"
