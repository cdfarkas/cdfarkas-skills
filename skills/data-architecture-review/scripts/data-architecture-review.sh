#!/usr/bin/env bash
#
# Inventory of the data and access architecture of a repository, check by check, and the
# checked review table. The checks live in checks.tsv, the stacks in references/stacks.tsv.
# Read-only: it greps the target repository and writes to stdout.

set -euo pipefail

usage() {
  cat <<USAGE
Inventories the evidence a repository holds for each check of checks.tsv (tier 1 baseline,
tier 2 decide now, tier 3 cheap later, plus the checks of each detected technology pack) and
renders the review table once the agent has judged each check. Read-only.

Usage: $(basename "${0}") <command> [--root DIR] [--real-data]

Commands:
  inventory   detected stacks and packs, decision docs, then per check: why, sources,
              doc and code hits (file:line), derived facts and hand-offs
  table       read one row per check on stdin, "id<TAB>status<TAB>evidence<TAB>note",
              check it against the repository and print the review table
  catalog     validate checks.tsv and references/stacks.tsv and list the checks
  -h, --help  show this help

--root defaults to the git top level, else the current directory. --real-data: real
personal data is stored, so the checks of tier 2+ count as tier 1.
Tier 1 statuses: in place, partial, missing, n/a. Tier 2: decided, partly decided,
not decided, n/a. A tier 1 check that is partial or missing is a blocker.
USAGE
}

die() { printf 'data-architecture-review: %s\n' "$*" >&2; exit 2; }

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECKS="$SKILL_DIR/checks.tsv"
STACKS="$SKILL_DIR/references/stacks.tsv"
MAX=6
VENDORS='openai|anthropic|mistral|gemini|bedrock|vertex|sentry|datadog|sendgrid|mailgun|twilio|stripe|supabase|vercel|neon\.tech|posthog|segment\.(io|com)|amplitude|mixpanel'

ROOT=""
REAL=0
CMD="${1:-}"
[ $# -gt 0 ] && shift
while [ $# -gt 0 ]; do
  case "$1" in
    --root) [ $# -ge 2 ] || die "--root needs a directory"; ROOT="$2"; shift 2 ;;
    --real-data) REAL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done
case "$CMD" in
  -h|--help) usage; exit 0 ;;
  "") usage; exit 2 ;;
  inventory|table|catalog) ;;
  *) die "unknown command: $CMD (inventory, table or catalog)" ;;
esac

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Catalog: one check per line, 9 tab-separated fields; comment lines start with #.
grep -v '^#' "$CHECKS" | grep -v '^[[:space:]]*$' | tr -d '\r' > "$TMP/checks" || die "cannot read $CHECKS"
grep -v '^#' "$STACKS" | grep -v '^[[:space:]]*$' | tr -d '\r' > "$TMP/stacks" || die "cannot read $STACKS"
problems="$(awk -F'\t' -v stacks="$TMP/stacks" -v skill="$SKILL_DIR" '
  BEGIN { while ((getline l < stacks) > 0) { split(l, s, "\t"); known[s[1]] = s[2] } }
  {
    where = "checks.tsv line " NR " (" $1 ")"
    if (NF != 9) { print where ": " NF " fields, expected 9"; next }
    if ($1 !~ /^[A-Z][0-9][0-9]$/) print where ": id must be a capital letter and two digits"
    if ($1 in seen) print where ": duplicate id"
    seen[$1] = 1
    if ($2 !~ /^(1|2|2\+|3)$/) print where ": tier must be 1, 2, 2+ or 3"
    if ($3 != "any" && !($3 in known)) print where ": tech \"" $3 "\" is not a stack of references/stacks.tsv"
    if ($3 != "any" && ($3 in known) && known[$3] == "-") print where ": tech \"" $3 "\" has no pack"
    if ($4 == "") print where ": no name"
    if ($5 == "" || $5 !~ /[0-9§(]/) print where ": no primary source with its section (no source, no check)"
    if ($6 == "") print where ": no why"
    if ($9 != "-") refines[$1] = $9
    tier[$1] = $2
  }
  END {
    for (c in refines) if (tier[refines[c]] != "1") print "checks.tsv (" c "): refines " refines[c] ", which is not a tier 1 check"
    for (t in known) if (known[t] != "-") {
      f = skill "/" known[t]
      if ((getline x < f) < 0) print "references/stacks.tsv: pack file " known[t] " is missing"
    }
  }' "$TMP/checks")"
[ -z "$problems" ] || { printf '%s\n' "$problems" >&2; die "invalid catalog"; }

tier_of() { t="$(field "$1" 2)"; if [ "$t" = "2+" ]; then if [ "$REAL" -eq 1 ]; then t=1; else t=2; fi; fi; echo "$t"; }
field() { x="$(awk -F'\t' -v id="$1" -v n="$2" '$1 == id { print $n }' "$TMP/checks")"; printf '%s\n' "${x//VENDORS/$VENDORS}"; }

if [ "$CMD" = catalog ]; then
  awk -F'\t' '{ printf "%s  tier %s  %-10s %s\n", $1, $2, $3, $4 }' "$TMP/checks"
  echo "catalog ok: $(wc -l < "$TMP/checks" | tr -d ' ') checks"
  exit 0
fi

if [ -z "$ROOT" ]; then
  if ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then :; else ROOT="$(pwd)"; fi
fi
[ -d "$ROOT" ] || die "no such directory: $ROOT"
ROOT="$(cd "$ROOT" && pwd)"

(cd "$ROOT" && find . \( -name .git -o -name node_modules -o -name vendor -o -name dist -o -name build \
    -o -name .next -o -name target -o -name coverage -o -name .venv -o -name __pycache__ \) -prune \
    -o -type f -print) | sed 's|^\./||' | LC_ALL=C sort > "$TMP/raw" || true
awk '!(/(^|\/)\.env(\.[^\/]*)?$/ && !/\.(example|sample|template|dist)$/)' "$TMP/raw" \
  | grep -vE '(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|go\.sum)$|\.(min\.js|map|png|jpe?g|gif|svg|ico|pdf|zip)$' \
  | LC_ALL=C sort > "$TMP/all" || true
[ -s "$TMP/all" ] || die "no readable file under $ROOT"

DOC_RE='(^|/)(adrs?|decisions?|architecture|rfcs?|design)(/|[-_.])|(^|/)(ARCHITECTURE|DESIGN|SECURITY|PRIVACY|DATA)[^/]*\.md$|^docs/.*\.(md|adoc|txt)$'
grep -iE "$DOC_RE" "$TMP/all" | grep -iE '\.(md|adoc|txt|rst)$' > "$TMP/docs" || true
grep -vxF -f "$TMP/docs" "$TMP/all" > "$TMP/code" || true
if [ ! -s "$TMP/docs" ]; then : > "$TMP/docs"; cp "$TMP/all" "$TMP/code"; fi

grep_in() {
  [ -s "$1" ] && [ -n "$2" ] || return 0
  (cd "$ROOT" && tr '\n' '\0' < "$1" | xargs -0 grep -nIiE -e "$2" --) || true
}

show() {
  awk -v k="$1" -v max="$MAX" '{
    i = index($0, ":"); p = substr($0, 1, i - 1); r = substr($0, i + 1)
    j = index(r, ":"); ln = substr(r, 1, j - 1); t = substr(r, j + 1)
    gsub(/\r/, "", t); sub(/^[ \t]+/, "", t)
    if (length(t) > 160) t = substr(t, 1, 157) "..."
    n++
    if (n <= max) printf "%-9s %s:%s: %s\n", k, p, ln, t
  } END { if (n > max) printf "%-9s (+%d more)\n", k, n - max }'
}

count() { if [ -s "$1" ]; then wc -l < "$1" | tr -d ' '; else echo 0; fi; }
join() { tr '\n' ' ' < "$1" | sed 's/ $//'; }

# Stacks are detected from manifests, schemas, migrations, compose and CI files only: ignore-files,
# docs and lockfiles (transitive dependencies) name databases a project does not use.
grep -E '(^|/)(package\.json|requirements[^/]*\.txt|pyproject\.toml|Pipfile|Gemfile|go\.mod|Cargo\.toml|composer\.json|pom\.xml|build\.gradle(\.kts)?|[^/]*\.csproj|mix\.exs|(docker-)?compose[^/]*\.ya?ml|Dockerfile[^/]*|\.gitlab-ci\.ya?ml|\.env\.(example|sample|template|dist)|[^/]*\.prisma|[^/]*\.sql)$|(^|/)\.github/workflows/[^/]*\.ya?ml$|(^|/)migrations?/' \
  "$TMP/raw" > "$TMP/stackfiles" || true
: > "$TMP/packs"
: > "$TMP/stacklines"
while IFS= read -r line; do
  st="$(printf '%s' "$line" | cut -f1)"; pk="$(printf '%s' "$line" | cut -f2)"; pat="$(printf '%s' "$line" | cut -f3)"
  grep_in "$TMP/stackfiles" "$pat" > "$TMP/sh"
  hit="$(sed -n 1p "$TMP/sh" | cut -d: -f1-2)"
  [ -n "$hit" ] || continue
  if [ "$pk" = "-" ]; then
    echo "stack     $st ($hit): no pack, generic checks only" >> "$TMP/stacklines"
  else
    echo "$st" >> "$TMP/packs"
    echo "pack      $st ($hit): read $pk" >> "$TMP/stacklines"
  fi
done < "$TMP/stacks"
[ -s "$TMP/stacklines" ] || echo "stack     none detected: no pack, generic checks only" > "$TMP/stacklines"
awk -F'\t' -v packs="$TMP/packs" 'BEGIN { while ((getline p < packs) > 0) on[p] = 1 }
  $3 == "any" || ($3 in on) { print $1 "\t" $2 }' "$TMP/checks" > "$TMP/inscope"
awk -F'\t' '$2 != 3 { print $1 }' "$TMP/inscope" > "$TMP/active"

# A tier 1 gap blocks once the system serves users: an HTTP entry point, a login route or a user table.
grep_in "$TMP/code" "[\"'](express|fastify|koa|@hapi/hapi|@nestjs/core|next|nuxt|react-dom|vue|svelte|@sveltejs/kit|@remix-run/node|hono)[\"'][[:space:]]*:|^[[:space:]]*(flask|django|fastapi|starlette|aiohttp|rails|sinatra)\b|(app|router|server)\.(get|post|put|patch|delete|listen|route)\(|@(app|router|bp)\.(get|post|put|patch|delete|route)\(|@(Get|Post|Put|Patch|Delete|Controller)\(|export (default )?(async )?function (handler|GET|POST|PUT|PATCH|DELETE)\b|http\.HandleFunc|urlpatterns|create table (if not exists )?[a-z_.\"]*(users|accounts|members)\b|^[[:space:]]*model (User|Account|Member)[[:space:]]*\{" > "$TMP/serves"
SERVES="$(sed -n 1p "$TMP/serves" | cut -d: -f1-2)"

rls_facts() {
  grep_in "$TMP/all" 'postgres(ql)?://[a-z0-9_]+' | grep -ioE 'postgres(ql)?://[a-z0-9_]+' \
    | sed -E 's|.*://||' | tr 'A-Z' 'a-z' | sort -u > "$TMP/conn" || true
  if [ -s "$TMP/conn" ]; then
    printf 'fact      application connects as: %s\n' "$(join "$TMP/conn")"
    grep -qx postgres "$TMP/conn" && echo "fact      'postgres' is the bootstrap superuser of most installs: row security never applies to a superuser"
  fi
  grep -E '\.sql$|(^|/)migrations?/' "$TMP/code" > "$TMP/sql" || true
  [ -s "$TMP/sql" ] || return 0
  norm() { (cd "$ROOT" && tr '\n' '\0' < "$TMP/sql" | xargs -0 cat) | tr 'A-Z' 'a-z' | tr -s ' \t' '  ' | tr -d '"`'; }
  norm | grep -oE 'create (role|user) [a-z0-9_]+[^;]*bypassrls' | grep -v nobypassrls | awk '{print $3}' | sort -u > "$TMP/bypass" || true
  if [ -s "$TMP/conn" ] && [ -n "$(comm -12 "$TMP/bypass" "$TMP/conn")" ]; then
    printf 'fact      the application role %s is created with BYPASSRLS: no row security policy applies to it\n' \
      "$(comm -12 "$TMP/bypass" "$TMP/conn" | tr '\n' ' ' | sed 's/ $//')"
  fi
  norm | grep -oE 'create table (if not exists )?[a-z0-9_.]+' | sed -E 's/.* //' | awk -F. '{print $NF}' | sort -u > "$TMP/created" || true
  [ -s "$TMP/created" ] || return 0
  norm | grep -oE 'alter table (if exists )?(only )?[a-z0-9_.]+ enable row level security' \
    | sed -E 's/^alter table (if exists )?(only )?//; s/ enable row level security$//' | awk -F. '{print $NF}' | sort -u > "$TMP/enabled" || true
  norm | grep -oE 'alter table (if exists )?(only )?[a-z0-9_.]+ force row level security' \
    | sed -E 's/^alter table (if exists )?(only )?//; s/ force row level security$//' | awk -F. '{print $NF}' | sort -u > "$TMP/forced" || true
  norm | grep -oE 'alter table (if exists )?(only )?[a-z0-9_.]+ owner to [a-z0-9_]+' | sed -E 's/.* owner to //' | sort -u > "$TMP/owners" || true
  norm | grep -oE 'using \( *[a-z0-9_.]+ *= *current_setting' | sed -E 's/using \( *//; s/ *=.*//' | awk -F. '{print $NF}' | sort -u > "$TMP/polcols" || true
  comm -23 "$TMP/created" "$TMP/enabled" > "$TMP/norls"
  comm -23 "$TMP/enabled" "$TMP/forced" > "$TMP/notforced"
  printf 'fact      row security: %s tables created, %s with row level security enabled, %s forced\n' \
    "$(count "$TMP/created")" "$(count "$TMP/enabled")" "$(count "$TMP/forced")"
  [ -s "$TMP/enabled" ] || return 0
  [ -s "$TMP/polcols" ] && printf 'fact      policies filter on: %s\n' "$(join "$TMP/polcols")"
  [ -s "$TMP/norls" ] && printf 'fact      tables without row level security: %s\n' "$(join "$TMP/norls")"
  [ -s "$TMP/notforced" ] && printf 'fact      row security enabled but not forced (the table owner bypasses it): %s\n' "$(join "$TMP/notforced")"
  [ -s "$TMP/owners" ] && printf 'fact      table owner role(s): %s\n' "$(join "$TMP/owners")"
  if [ -s "$TMP/notforced" ] && [ -s "$TMP/conn" ] && [ -n "$(comm -12 "$TMP/owners" "$TMP/conn")" ]; then
    printf 'fact      the application role %s owns tables whose row security is not forced: their policies do not filter it\n' \
      "$(comm -12 "$TMP/owners" "$TMP/conn" | tr '\n' ' ' | sed 's/ $//')"
  fi
  return 0
}

facts_for() {
  case "$1" in
    B02)
      rls_facts
      grep_in "$TMP/code" "x-(tenant|org|organi[sz]ation|workspace|company|team)(-id)?|(query|body|params|headers)(\.|\[['\"])(tenant|org|organi[sz]ation|workspace|company|team)_?id|searchparams\.get\(['\"](tenant|org|company|team)" > "$TMP/cl"
      show client < "$TMP/cl"
      [ -s "$TMP/cl" ] && echo "fact      tenant or organisation id read from the request: check it is only a selector checked against the session" ;;
    B07)
      echo "fact      migration files: $(grep -ciE '(^|/)migrations?/' "$TMP/all" || true)" ;;
    B08)
      b="$(grep_in "$TMP/code" 'backup|pg_dump|pg_basebackup|sauvegard' | wc -l | tr -d ' ')"
      r="$(grep_in "$TMP/code" 'restor|pg_restore' | wc -l | tr -d ' ')"
      echo "fact      backup lines in code and config: $b, restore lines: $r"
      [ "$r" -eq 0 ] && echo "fact      no restore step and no restore test found" ;;
    B09)
      grep_in "$TMP/code" '(console\.(log|info|warn|error|debug)|logger\.|\blog\.(info|debug|warn|error)|logging\.|print\(|println|fmt\.print|slog\.)' \
        | grep -iE 'email|phone|first_?name|last_?name|full_?name|birth|address|password|token|ssn|diagnos|patient|req\.body|request\.body' > "$TMP/lp" || true
      show log-pii < "$TMP/lp"
      grep_in "$TMP/code" 'senddefaultpii|send_default_pii' > "$TMP/lp"
      show log-pii < "$TMP/lp" ;;
    B10)
      f="$(grep -E '(^|/)(renovate\.json5?|\.renovaterc(\.json)?|\.github/dependabot\.ya?ml)$' "$TMP/all" || true)"
      if [ -n "$f" ]; then echo "fact      update bot config: $f"; else echo "fact      no Renovate or Dependabot config"; fi ;;
    B11)
      m="$(grep -iE '(^|/)migrations?/|\.sql$' "$TMP/code" || true)"
      if [ -n "$m" ]; then
        if printf '%s\n' "$m" | grep -qiE 'down|rollback|revert' \
          || { grep_in "$TMP/code" 'def downgrade|exports\.down|async down\(|\+migrate down|migrate:down' > "$TMP/down"; [ -s "$TMP/down" ]; }; then
          echo "fact      down migrations found"
        else
          echo "fact      migrations without a down step: redeploying the previous version does not undo an applied schema change"
        fi
      fi ;;
    D05)
      grep_in "$TMP/all" '(retention|retain|conserv|kept|keep|garder|purge)[^0-9]{0,40}[0-9]+ ?(days?|jours?|months?|mois|years?|ans)' > "$TMP/ret"
      grep_in "$TMP/code" 'cron|schedule|@daily|pg_cron|\bttl\b|expire_?after|purge|lifecycle|retention_?(days|policy)|-mtime|--max-age' > "$TMP/mech"
      show retention < "$TMP/ret"
      show purge < "$TMP/mech"
      if [ -s "$TMP/ret" ] && [ ! -s "$TMP/mech" ]; then
        echo "fact      a retention period is documented but no purge mechanism (job, scheduled query, TTL) was found: a retention no mechanism enforces is not a retention period"
      elif [ -s "$TMP/mech" ] && [ ! -s "$TMP/ret" ]; then
        echo "fact      purge code found but no documented retention period"
      fi ;;
    D10)
      grep -iE '\.(sql|prisma)$|(^|/)(migrations?|models?|schema)/' "$TMP/code" > "$TMP/schemaf" || true
      [ -s "$TMP/schemaf" ] || return 0
      (cd "$ROOT" && tr '\n' '\0' < "$TMP/schemaf" | xargs -0 cat) | tr 'A-Z' 'a-z' \
        | grep -oE '\b(email|phone[a-z_]*|[a-z_]*_name|full_?name|first_?name|last_?name|clientname|birth[a-z_]*|[a-z_]*address|nir|ssn|[a-z_]*iban|ip_?addr[a-z_]*|latitude|longitude|geoloc[a-z_]*|diagnos[a-z_]*)\b' \
        | sort -u > "$TMP/pfields" || true
      : > "$TMP/doctext"
      [ -s "$TMP/docs" ] && (cd "$ROOT" && tr '\n' '\0' < "$TMP/docs" | xargs -0 cat) | tr 'A-Z' 'a-z' > "$TMP/doctext"
      : > "$TMP/unnamed"
      while IFS= read -r pf; do grep -qF "$pf" "$TMP/doctext" || echo "$pf" >> "$TMP/unnamed"; done < "$TMP/pfields"
      [ -s "$TMP/unnamed" ] && echo "fact      personal fields in the schema that no decision doc names: $(join "$TMP/unnamed")" ;;
    D04)
      grep_in "$TMP/code" 'posthog|segment\.(io|com)|analytics\.track|amplitude|mixpanel|gtag\(|google-analytics|plausible|matomo' > "$TMP/an"
      show analytics < "$TMP/an" ;;
    D07)
      [ -s "$TMP/c" ] && echo "handoff   dpa-review: a provider is named; its processing agreement goes to that skill" ;;
    D08)
      [ -s "$TMP/c" ] && echo "handoff   fr-dpia: sensitive-data markers found; the DPIA question goes to that skill" ;;
  esac
  return 0
}

tier_label() {
  case "$(field "$1" 2):$(tier_of "$1")" in
    2+:1) echo "tier 1 baseline (2+, real data)" ;;
    2+:2) echo "tier 2 decide now (tier 1 once real data exists)" ;;
    *:1) echo "tier 1 baseline" ;;
    *:2) echo "tier 2 decide now" ;;
    *) echo "tier 3 cheap later" ;;
  esac
}

later_list() {
  echo "Cheap later (tier 3, once the checks above hold; do not build them now):"
  awk -F'\t' -v scope="$TMP/inscope" 'BEGIN { while ((getline l < scope) > 0) { split(l, a, "\t"); in_[a[1]] = 1 } }
    $2 == 3 && ($1 in in_) { printf "- %s %s: %s\n", $1, $4, $6 }' "$TMP/checks"
}

inventory() {
  printf 'data-architecture-review inventory\nroot: %s\nfiles scanned: %s\n' "$ROOT" "$(count "$TMP/all")"
  cat "$TMP/stacklines"
  if [ "$REAL" -eq 1 ]; then echo "real data: yes (tier 2+ checks count as tier 1)"
  else echo "real data: no (tier 2+ checks count as tier 2; pass --real-data once real personal data is stored)"; fi
  if [ -n "$SERVES" ]; then echo "serves users: yes ($SERVES): a tier 1 gap is a blocker"
  elif [ "$REAL" -eq 1 ]; then echo "serves users: no entry point found, but real data is stored: a tier 1 gap is a blocker"
  else echo "serves users: no entry point, login route or user table found: a tier 1 gap is 'not yet' until one exists or --real-data"; fi
  printf 'decision docs: %s (read each one in full)\n' "$(count "$TMP/docs")"
  sed 's/^/  /' "$TMP/docs"
  while IFS= read -r id; do
    printf '\n--- %s | %s | %s\n' "$id" "$(tier_label "$id")" "$(field "$id" 4)"
    tech="$(field "$id" 3)"; [ "$tech" = any ] || echo "pack:     $tech"
    printf 'why:      %s\nsource:   %s\n' "$(field "$id" 6)" "$(field "$id" 5)"
    grep_in "$TMP/docs" "$(field "$id" 7)" \
      | awk '{ print (($0 ~ /^([^:]*\/)?(adrs?|decisions?)\//) ? 0 : 1) "\t" $0 }' | sort -s -k1,1n | cut -f2- > "$TMP/d"
    grep_in "$TMP/code" "$(field "$id" 8)" > "$TMP/c"
    show doc < "$TMP/d"
    show code < "$TMP/c"
    facts_for "$id"
    d="$(count "$TMP/d")"; c="$(count "$TMP/c")"
    if [ "$d" -gt 0 ] && [ "$c" -gt 0 ]; then s="doc+code"
    elif [ "$d" -gt 0 ] && [ "$(tier_of "$id")" = 1 ]; then s="no code or config evidence; doc prose only supports"
    elif [ "$d" -gt 0 ]; then s="doc only"
    elif [ "$c" -gt 0 ]; then s="code only"; else s="none"; fi
    printf 'signal:   %s (%s doc, %s code)\n' "$s" "$d" "$c"
  done < "$TMP/active"
  echo
  later_list
}

table() {
  printf '| Check | Tier | Name | Status | Blocker | Evidence in the repo | Note |\n|---|---|---|---|---|---|---|\n' > "$TMP/out"
  n=0; err=0; : > "$TMP/seen"; : > "$TMP/blockers"
  while IFS= read -r line || [ -n "$line" ]; do
    n=$((n + 1))
    line="$(printf '%s' "$line" | tr -d '\r')"
    [ -n "$line" ] || continue
    id="$(printf '%s' "$line" | cut -f1)"; st="$(printf '%s' "$line" | cut -f2)"
    ev="$(printf '%s' "$line" | cut -f3)"; note="$(printf '%s' "$line" | cut -f4-)"
    if ! grep -qx "$id" "$TMP/active"; then
      echo "table: line $n: '$id' is not an active tier 1 or tier 2 check (run inventory)" >&2; err=1; continue; fi
    if grep -qx "$id" "$TMP/seen"; then echo "table: line $n: $id appears twice" >&2; err=1; continue; fi
    echo "$id" >> "$TMP/seen"
    tier="$(tier_of "$id")"
    case "$tier:$st" in
      1:"in place"|1:partial|1:missing|1:n/a|2:decided|2:"partly decided"|2:"not decided"|2:n/a) ;;
      1:*) echo "table: line $n: $id status '$st' is not in place, partial, missing or n/a" >&2; err=1; continue ;;
      *) echo "table: line $n: $id status '$st' is not decided, partly decided, not decided or n/a" >&2; err=1; continue ;;
    esac
    refs="$(printf '%s' "$ev" | grep -oE '[A-Za-z0-9_./-]+:[0-9]+' || true)"
    indoc=0; nref=0; ncode=0
    for r in $refs; do
      f="${r%:*}"; l="${r##*:}"
      if [ ! -f "$ROOT/$f" ]; then echo "table: line $n: $id cites $f, which is not in the repository" >&2; err=1; continue; fi
      if [ "$l" -lt 1 ] || [ "$l" -gt "$(awk 'END{print NR}' "$ROOT/$f")" ]; then
        echo "table: line $n: $id cites $f:$l, past the end of the file" >&2; err=1; continue; fi
      nref=$((nref + 1))
      if grep -qxF "$f" "$TMP/docs"; then indoc=1; else ncode=$((ncode + 1)); fi
    done
    case "$tier:$st" in
      *:decided) [ "$indoc" -eq 1 ] || { echo "table: line $n: $id is 'decided' but cites no decision doc line (inventory lists the decision docs)" >&2; err=1; continue; } ;;
      1:"in place") [ "$ncode" -gt 0 ] || { echo "table: line $n: $id is 'in place' but cites no code or config line (a doc saying it exists is not evidence it does)" >&2; err=1; continue; } ;;
      *:partial|*:"partly decided") [ "$nref" -gt 0 ] || { echo "table: line $n: $id is '$st' but cites no file:line" >&2; err=1; continue; } ;;
      *:n/a) case "$note" in ""|-) echo "table: line $n: $id is 'n/a' but the note gives no reason" >&2; err=1; continue ;; esac ;;
    esac
    blk="-"
    if [ "$tier" = 1 ] && { [ "$st" = missing ] || [ "$st" = partial ]; }; then
      if [ -n "$SERVES" ] || [ "$REAL" -eq 1 ]; then blk="BLOCKER"; else blk="not yet"; fi
      echo "$id" >> "$TMP/blockers"
    fi
    [ -n "$ev" ] || ev="-"; [ -n "$note" ] || note="-"
    printf '| %s | %s | %s | %s | %s | %s | %s |\n' "$id" "$tier" "$(field "$id" 4)" "$st" "$blk" "$ev" "$note" >> "$TMP/out"
  done
  while IFS= read -r id; do
    grep -qx "$id" "$TMP/seen" || { echo "table: check $id has no row" >&2; err=1; }
  done < "$TMP/active"
  [ "$err" -eq 0 ] || exit 2
  cat "$TMP/out"
  echo
  # A pack check that refines a generic check counted as a gap is listed under it, not counted again.
  grouped="$(awk -F'\t' -v bl="$TMP/blockers" '
    BEGIN { while ((getline x < bl) > 0) { on[x] = 1; order[++n] = x } }
    { parent[$1] = $9 }
    END {
      for (i = 1; i <= n; i++) { c = order[i]; p = parent[c]; if (p != "-" && (p in on)) kids[p] = kids[p] (kids[p] == "" ? "" : ", ") c }
      for (i = 1; i <= n; i++) { c = order[i]; p = parent[c]; if (p != "-" && (p in on)) continue
        roots++; out = out (out == "" ? "" : ", ") c (c in kids ? " (with " kids[c] ")" : "") }
      printf "%d\t%d\t%s\n", roots, n, out
    }' "$TMP/checks")"
  roots="$(printf '%s' "$grouped" | cut -f1)"; rows="$(printf '%s' "$grouped" | cut -f2)"; list="$(printf '%s' "$grouped" | cut -f3-)"
  if [ "$rows" -eq 0 ]; then
    echo "Blockers: none"
  elif [ -n "$SERVES" ] || [ "$REAL" -eq 1 ]; then
    echo "Blockers: $roots ($rows rows; tier 1 baseline missing or partial; fix before any user touches the system, even an alpha on fake data): $list"
  else
    echo "Blockers: none yet (no entry point, login route or user table found, and no --real-data)"
    echo "Not yet: $roots ($rows rows; tier 1 gaps that become blockers once the system serves users or stores real data): $list"
  fi
  sed -E 's/^(pack|stack) +/Stack: /' "$TMP/stacklines"
  echo
  later_list
}

"$CMD"
