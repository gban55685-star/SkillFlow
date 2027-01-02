#!/usr/bin/env bash
set -euo pipefail
DB_URL="${1:-postgresql://skillflow:skillflow_pqc_change_me@localhost:5432/skillflow_pqc}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for sql in \
  "$ROOT/01_schema/001_extensions_and_types.sql" \
  "$ROOT/01_schema/002_core_tables.sql" \
  "$ROOT/02_glossary_terms/seed_terms.sql" \
  "$ROOT/03_couplings/seed_couplings.sql" \
  "$ROOT/04_contracts/seed_contracts.sql" \
  "$ROOT/05_errors/seed_errors.sql" \
  "$ROOT/06_relations/seed_relations.sql" \
  "$ROOT/07_views_and_queries/001_views.sql"
do
  echo "==> Applying $(basename "$sql")"
  psql "$DB_URL" -v ON_ERROR_STOP=1 -f "$sql"
done

echo "==> Running recursive blast-radius check for SF-TERM-CTR-01 (量敏封缄)"
psql "$DB_URL" -v ON_ERROR_STOP=1 -f "$ROOT/07_views_and_queries/002_recursive_blast_radius.sql"
