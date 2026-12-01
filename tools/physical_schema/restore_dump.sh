#!/usr/bin/env bash
# Step 1.3 (A): restore the ADempiere seed dump in a PostgreSQL 15 container.
#
# Source: target/data/seed/Adempiere_pg.jar, entry Adempiere_pg.dmp (plain-SQL
# pg_dump 15.1, schema adempiere). See README of 01-schema-reconstruction/
# physical-schema, section "Source of the physical schema".
#
# Idempotent: if the container already holds a complete restore (marker file
# written at the end of a successful restore), nothing is done. A container
# without the marker (restore interrupted, or created by hand) is removed and
# recreated, because its content cannot be trusted.
#
# Usage (from anywhere):
#   tools/physical_schema/restore_dump.sh
# Environment (optional):
#   PS_CONTAINER  container name   (default: ps-check). extract_ps.py reads the
#                 same variable, so both scripts always use the same container.
#   PS_IMAGE      PostgreSQL image (default: postgres:15 pinned by digest, see IMAGE)
#
# Output: workspace/ps/dump.sql, workspace/ps/restore.log, a running container.
# Exit code: 0 on success, non-zero on any error (the restore stops at the
# first SQL error: psql -v ON_ERROR_STOP=1).
#
# Author: Claude Opus 5.5 (AI-generated), 29.11.2026. To be reviewed by the group.
# Prompt, model and checks: AI_USAGE.md, section "1.3 Physical schema extraction".

set -euo pipefail
cd "$(dirname "$0")/../.."

CONTAINER="${PS_CONTAINER:-ps-check}"
# postgres:15 is a moving tag: the digest pins the exact image (multi-platform
# index, PostgreSQL 15.20, the image used for the group's run of 01.12.2026).
IMAGE="${PS_IMAGE:-postgres:15@sha256:91b9edc40277faf94bc1e3d7ae621b185fa70f3099b94309c4731a8296114870}"
JAR="target/data/seed/Adempiere_pg.jar"
DUMP="workspace/ps/dump.sql"
LOG="workspace/ps/restore.log"
MARKER="/ps_restore_complete"   # inside the container, survives stop/start, not rm
WAIT_S=180

log() { echo "[restore_dump] $*"; }
die() { echo "[restore_dump] ERROR: $*" >&2; exit 1; }

container_exists()  { [ -n "$(docker ps -aq --filter "name=^${CONTAINER}\$")" ]; }
container_running() { [ "$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null)" = "true" ]; }

# Wait for the *final* server. The image first starts a temporary server to run
# the init scripts, and pg_isready already answers OK during that phase. The
# line "PostgreSQL init process complete" is printed between the two servers.
wait_ready() {
  local i
  for ((i = 0; i < WAIT_S; i++)); do
    # grep without -q: with -q, grep stops at the first match, docker logs gets
    # SIGPIPE and, with pipefail, the test fails although the line is there.
    if docker logs "$CONTAINER" 2>&1 | grep 'PostgreSQL init process complete' >/dev/null &&
       docker exec "$CONTAINER" pg_isready -U postgres -d adempiere -q 2>/dev/null; then
      return 0
    fi
    container_running || die "container $CONTAINER stopped, see: docker logs $CONTAINER"
    sleep 1
  done
  die "server not ready after ${WAIT_S}s, see: docker logs $CONTAINER"
}

# --- Already restored? -------------------------------------------------------
# A container created from another image (for example by hand with the moving
# tag postgres:15) is recreated, so that every run uses the same pinned image.
if container_exists; then
  current_image=$(docker inspect -f '{{.Config.Image}}' "$CONTAINER")
  if [ "$current_image" != "$IMAGE" ]; then
    log "container $CONTAINER runs $current_image, not $IMAGE: recreating it"
  else
    container_running || { log "starting existing container $CONTAINER"; docker start "$CONTAINER" >/dev/null; }
    if docker exec "$CONTAINER" test -f "$MARKER"; then
      wait_ready
      log "container $CONTAINER already holds a complete restore: nothing to do"
      log "image: $IMAGE"
      exit 0
    fi
    log "container $CONTAINER exists without a complete restore: recreating it"
  fi
  docker rm -f "$CONTAINER" >/dev/null
fi

# --- Extract the dump --------------------------------------------------------
[ -f "$JAR" ] || die "$JAR not found (is the submodule checked out? git submodule update --init)"
mkdir -p workspace/ps
if [ ! -s "$DUMP" ] || [ "$JAR" -nt "$DUMP" ]; then
  log "extracting $DUMP"
  # The entry name is mandatory: without it, META-INF/MANIFEST.MF is written in
  # front of the dump and the restore fails on "syntax error at or near Manifest".
  unzip -p "$JAR" Adempiere_pg.dmp > "$DUMP.tmp"
  mv "$DUMP.tmp" "$DUMP"
fi
first=$(head -c 200 "$DUMP")
[[ $first == *"-- PostgreSQL database dump"* ]] || die "$DUMP does not start like a pg_dump file"

# --- Start the container -----------------------------------------------------
log "starting $IMAGE as $CONTAINER"
docker run -d --name "$CONTAINER" \
  -e POSTGRES_PASSWORD=check -e POSTGRES_DB=adempiere \
  -v "$PWD/$DUMP:/dump.sql:ro" "$IMAGE" >/dev/null
wait_ready
log "image: $IMAGE $(docker image inspect -f '{{index .RepoDigests 0}}' "$IMAGE" 2>/dev/null || true)"

# --- Restore -----------------------------------------------------------------
# The dump grants rights to the role adempiere: it must exist first.
docker exec "$CONTAINER" psql -U postgres -d adempiere -X -q -v ON_ERROR_STOP=1 -c 'CREATE ROLE adempiere'
log "restoring the dump (30 s to a few minutes), log in $LOG"
if ! docker exec "$CONTAINER" psql -U postgres -d adempiere -X -q -v ON_ERROR_STOP=1 -f /dump.sql > "$LOG" 2>&1; then
  tail -5 "$LOG" >&2
  die "restore failed, see $LOG"
fi
if grep -q ERROR "$LOG"; then die "ERROR lines in $LOG"; fi

n=$(docker exec "$CONTAINER" psql -U postgres -d adempiere -X -At \
      -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'adempiere'")
log "tables in schema adempiere: $n (expected: 1177)"

docker exec "$CONTAINER" touch "$MARKER"
log "done"
