#!/bin/sh
# Database eerst, daarna bestanden: bestandsnamen zijn onveranderlijk en de app
# verwijdert geen opgeslagen documenten. Uitvoeren onder een beperkt serviceaccount.
set -eu
umask 077
: "${WBSO_PRIVATE_ROOT:?WBSO_PRIVATE_ROOT ontbreekt}"
: "${WBSO_BACKUP_ROOT:?WBSO_BACKUP_ROOT ontbreekt}"
: "${WBSO_DB_NAME:?WBSO_DB_NAME ontbreekt}"
: "${WBSO_DB_USER:?WBSO_DB_USER ontbreekt}"
: "${WBSO_DB_HOST:?WBSO_DB_HOST ontbreekt}"
: "${WBSO_DB_PASSWORD:?WBSO_DB_PASSWORD ontbreekt}"
[ -d "$WBSO_PRIVATE_ROOT" ] || { echo 'Privéopslag ontbreekt' >&2; exit 1; }
mkdir -p "$WBSO_BACKUP_ROOT"
work=$(mktemp -d "$WBSO_BACKUP_ROOT/.wbso-incomplete-XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
PGPASSWORD="$WBSO_DB_PASSWORD" pg_dump --host="$WBSO_DB_HOST" --port="${WBSO_DB_PORT:-5432}" --username="$WBSO_DB_USER" --no-owner --no-acl --format=custom --file="$work/database.dump" "$WBSO_DB_NAME"
pg_restore --list "$work/database.dump" >/dev/null
tar -C "$WBSO_PRIVATE_ROOT" -czf "$work/documenten.tar.gz" .
tar -tzf "$work/documenten.tar.gz" >/dev/null
(cd "$work" && sha256sum database.dump documenten.tar.gz > SHA256SUMS && sha256sum -c SHA256SUMS >/dev/null)
final="$WBSO_BACKUP_ROOT/wbso-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mv "$work" "$final"
trap - EXIT HUP INT TERM
printf 'Backup gereed: %s\n' "$final"
