#!/usr/bin/env bash
# Step 2.1: run SQLInspect on the ADempiere core module (target/base).
# Usage: run_sqlinspect_base.sh [--schema]
#   no option  run without schema  -> 02-access-analysis/sqlinspect-results/raw/base/adempiere-base-*
#   --schema   run with the physical schema of step 1.3 (ps_dbmain.sql), so that
#              *-schema.xml and *-taa.xml are filled
#                                  -> 02-access-analysis/sqlinspect-results/raw/base-schema/adempiere-base-*
#
# Same options as run_sqlinspect_asset.sh. base/ is analysed because most
# ADempiere SQL goes through the DB helper class (org.compiere.util.DB) and
# the generated X_*/I_* model classes, which live in base/, not in the asset
# module. Takes about 35 s and 1 GB of memory.

set -euo pipefail
cd "$(dirname "$0")/../.."

OUT="02-access-analysis/sqlinspect-results/raw/base"
SCHEMA_ARGS=()

if [ $# -gt 1 ]; then
  echo "usage: $0 [--schema]" >&2; exit 2
fi

case "${1:-}" in
  "")       ;;                       # no option: original run, without schema
  --schema) SCHEMA_ARGS=(-schema 01-schema-reconstruction/physical-schema/ps_dbmain.sql)
            OUT="$OUT-schema" ;;
  *)        echo "usage: $0 [--schema]" >&2; exit 2 ;;
esac

if [ ${#SCHEMA_ARGS[@]} -gt 0 ] && [ ! -f "${SCHEMA_ARGS[1]}" ]; then
  echo "error: ${SCHEMA_ARGS[1]} not found (run step 1.3 first)" >&2; exit 1
fi

mkdir -p "$OUT"

./tools/sqlinspect/sqlinspect.sh \
  -projectname adempiere-base \
  -projectdir target/base \
  -hotspotfinder JDBCHotspotFinder \
  -dialect MySQL \
  ${SCHEMA_ARGS[@]+"${SCHEMA_ARGS[@]}"} \
  -outdir "$OUT" \
  2>&1 | tee "$OUT/adempiere-base.log"
