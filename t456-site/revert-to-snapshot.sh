#!/bin/bash
# Troop 456 one-click revert (self-contained; Mac Mini M1 only).
# Restores t456-site code (app/ + Dockerfile), the Scout Portal (t456-scouts code + static, rebuilt
# image) and the Troop 456 parts of the shared Caddyfile from a snapshot, restarts/redeploys, then
# checks example.org /, /scouts/ and the leader portal.
#
# Usage: revert-to-snapshot.sh [--dry-run] [--include-db] [--skip-caddy] [SNAPSHOT_DIR]
#   SNAPSHOT_DIR defaults to the newest backups/t456-site-*-pre-simplify/
#   --include-db  also restore data/members.db (current DB is copied aside first). Off by default
#                 so RSVPs/payments/notes entered since the snapshot are not lost.
#   --skip-caddy  leave the Caddyfile alone.
# Caddy: only Troop 456 regions between "# >>> T456-SIMPLIFY" and "# <<< T456-SIMPLIFY" markers
# are undone (their "#ORIG " lines are put back), so other sites' Caddy edits are never clobbered.
# Every run (non-dry) first takes a pre-revert safety snapshot, so a revert can itself be reverted.
set -euo pipefail
export PATH="$HOME/.orbstack/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
DRY=0; DB=0; CADDY=1; SNAP=""
for a in "$@"; do case "$a" in
  --dry-run|-n) DRY=1;; --include-db) DB=1;; --skip-caddy) CADDY=0;;
  -h|--help) sed -n 2,16p "$0"; exit 0;; -*) echo "unknown arg $a" >&2; exit 2;; *) SNAP="$a";; esac; done
APPS=/Users/<USER>/apps; SITE=$APPS/t456-site; SCOUTS=$APPS/t456-scouts; HUB=$APPS/raspberry-pi-hub; CF=$HUB/Caddyfile
[[ -z "$SNAP" ]] && SNAP=$(ls -1d "$SITE"/backups/t456-site-*-pre-simplify 2>/dev/null | sort | head -1)
[[ -d "$SNAP" ]] || { echo "ERROR: snapshot dir not found: ${SNAP:-<none>}" >&2; exit 1; }
run(){ if [[ $DRY -eq 1 ]]; then echo "DRY-RUN: $*"; else echo "+ $*"; eval "$@"; fi; }
echo "== T456 revert from $SNAP (dry=$DRY include-db=$DB caddy=$CADDY)"
for f in t456-site.tgz t456-scouts.tgz members.db Caddyfile SHA256SUMS; do [[ -f "$SNAP/$f" ]] || { echo "ERROR: missing $SNAP/$f" >&2; exit 1; }; done
(cd "$SNAP" && shasum -a 256 -c SHA256SUMS --quiet) && echo "checksums OK"
TMP=$(mktemp -d /tmp/t456-revert.XXXXXX); trap 'rm -rf "$TMP"' EXIT
tar -xzf "$SNAP/t456-site.tgz" -C "$TMP"; tar -xzf "$SNAP/t456-scouts.tgz" -C "$TMP"
[[ -f "$TMP/t456-site/app/site.py" && -f "$TMP/t456-scouts/scout_portal.py" ]] || { echo "ERROR: snapshot archives incomplete" >&2; exit 1; }
echo "-- files that differ (t456-site/app):"; diff -rq --exclude=__pycache__ "$TMP/t456-site/app" "$SITE/app" | sed 's#'"$TMP"'#SNAP#' | head -40 || true
echo "-- files that differ (t456-scouts code):"; for f in scout_portal.py build_data.py make_portal.py Dockerfile; do cmp -s "$TMP/t456-scouts/$f" "$SCOUTS/$f" || echo "  $f"; done; diff -rq "$TMP/t456-scouts/static" "$SCOUTS/static" || true
# safety snapshot
if [[ $DRY -eq 0 ]]; then
  S=$(date +%Y%m%d-%H%M%S); SAFE="$SITE/backups/t456-site-$S-pre-revert"; mkdir -p "$SAFE"
  tar -C "$APPS" -czf "$SAFE/t456-site.tgz" --exclude='t456-site/backups' --exclude='t456-site/*.tgz' --exclude='t456-site/app-pre-*' --exclude='t456-site/data/members.db.bak-*' --exclude='*/__pycache__' t456-site
  tar -C "$APPS" -czf "$SAFE/t456-scouts.tgz" --exclude='t456-scouts/data-backup-*' --exclude='t456-scouts/backups' --exclude='*/__pycache__' t456-scouts
  sqlite3 "$SITE/data/members.db" ".backup '$SAFE/members.db'"; cp -a "$CF" "$SAFE/Caddyfile"; touch "$SAFE/.keep"
  (cd "$SAFE" && shasum -a 256 t456-site.tgz t456-scouts.tgz members.db Caddyfile > SHA256SUMS); echo "safety snapshot: $SAFE"
else echo "DRY-RUN: would take safety snapshot $SITE/backups/t456-site-<stamp>-pre-revert"; fi
# 1) t456-site code
run "rsync -a --delete --exclude=__pycache__ '$TMP/t456-site/app/' '$SITE/app/'"
run "cp -p '$TMP/t456-site/Dockerfile' '$SITE/Dockerfile'"
if [[ $DB -eq 1 ]]; then run "cp -p '$SITE/data/members.db' '$SITE/data/members.db.bak-$(date +%Y%m%d-%H%M%S)-pre-revert'"; run "sqlite3 '$SNAP/members.db' \".backup '$SITE/data/members.db'\""; fi
# 2) Scout Portal code (data/ JSON is left alone: the daily Scoutbook rebuild owns it)
for f in scout_portal.py build_data.py make_portal.py Dockerfile; do run "cp -p '$TMP/t456-scouts/$f' '$SCOUTS/$f'"; done
run "rsync -a --delete '$TMP/t456-scouts/static/' '$SCOUTS/static/'"
# 3) Caddy T456 regions
if [[ $CADDY -eq 1 ]]; then
  if grep -q '# >>> T456-SIMPLIFY' "$CF"; then
    python3 - "$CF" "$TMP/Caddyfile.new" <<'PY'
import sys,re
s=open(sys.argv[1]).read()
def undo(m):
    out=[]
    for l in m.group(1).splitlines():
        t=l.lstrip(" \t")
        if t.startswith("#ORIG "): out.append(l[:len(l)-len(t)]+t[6:])
    return "".join(x+"\n" for x in out)
s2=re.sub(r"[ \t]*# >>> T456-SIMPLIFY[^\n]*\n(.*?)[ \t]*# <<< T456-SIMPLIFY[^\n]*\n", undo, s, flags=re.S)
open(sys.argv[2],"w").write(s2)
PY
    echo "-- Caddyfile change:"; diff "$CF" "$TMP/Caddyfile.new" || true
    if [[ $DRY -eq 0 ]]; then cp -p "$CF" "$CF.bak-$(date +%Y%m%d-%H%M%S)-pre-t456-revert"; cat "$TMP/Caddyfile.new" > "$CF"  # same inode (bind mount)
      docker exec example-caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 || { echo "ERROR: Caddyfile invalid, restoring" >&2; cp -p "$(ls -1t "$CF".bak-*-pre-t456-revert | head -1)" "$TMP/cf.restore"; cat "$TMP/cf.restore" > "$CF"; exit 1; }
      docker exec example-caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile; echo "caddy reloaded"
    else echo "DRY-RUN: would validate + reload example-caddy"; fi
  else echo "Caddyfile: no T456-SIMPLIFY regions, nothing to undo"; fi
fi
# 4) redeploy
run "docker restart t456-site >/dev/null"
if [[ $DRY -eq 0 ]]; then
  if ! (cd "$HUB" && docker compose build t456-scouts >/dev/null && docker compose up -d --no-deps t456-scouts >/dev/null); then
    T=$(cat "$SNAP/t456-scouts.image-tag" 2>/dev/null || true); echo "WARN: rebuild failed; falling back to snapshot image ${T:-none}"
    [[ -n "$T" ]] && IMG=$(docker inspect t456-scouts --format '{{.Config.Image}}') && docker tag "$T" "$IMG" && (cd "$HUB" && docker compose up -d --no-deps --force-recreate t456-scouts)
  fi
else echo "DRY-RUN: (cd $HUB && docker compose build t456-scouts && docker compose up -d --no-deps t456-scouts)  [fallback: snapshot image $(cat "$SNAP/t456-scouts.image-tag" 2>/dev/null)]"; fi
# 5) verify
fail=0
for u in https://example.org/ https://example.org/scouts/ https://example.org/leaders/login; do
  code=000; for i in $(seq 1 12); do code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$u" || echo 000); [[ "$code" == 200 ]] && break; [[ $DRY -eq 1 ]] && break; sleep 5; done
  printf '%s %s\n' "$code" "$u"; [[ "$code" == 200 ]] || fail=1
done
[[ $fail -eq 0 ]] && echo "REVERT OK" || { echo "REVERT FINISHED WITH HTTP ERRORS" >&2; exit 1; }
