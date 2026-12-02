#!/usr/bin/env bash
# Step 2.1: run SQLInspect on the ADempiere asset module (org.adempiere.asset).
# Usage: run_sqlinspect_asset.sh [--schema]
#   no option  run without schema  -> 02-access-analysis/sqlinspect-results/raw/asset/adempiere-asset-*
#   --schema   run with the physical schema of step 1.3 (ps_dbmain.sql), so that
#              *-schema.xml and *-taa.xml are filled
#                                  -> 02-access-analysis/sqlinspect-results/raw/asset-schema/adempiere-asset-*
#
# - JDBC hotspots only (ADempiere does not use JPA/Spring for data access)
# - MySQL dialect: PostgreSQL is not supported by SQLInspect
# File paths in the results are container paths (/repo/target/...), so they do
# not depend on where the repository is cloned.
# Author: Claude Opus 5.5

set -euo pipefail
cd "$(dirname "$0")/../.."

OUT="02-access-analysis/sqlinspect-results/raw/asset"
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
  -projectname adempiere-asset \
  -projectdir target/org.adempiere.asset \
  -hotspotfinder JDBCHotspotFinder \
  -dialect MySQL \
  ${SCHEMA_ARGS[@]+"${SCHEMA_ARGS[@]}"} \
  -outdir "$OUT" \
  2>&1 | tee "$OUT/adempiere-asset.log"
