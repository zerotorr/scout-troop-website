#!/bin/bash
# Full Troop 456 snapshot in the format revert-to-snapshot.sh reads.
# Usage: snapshot-t456.sh <label>   -> backups/t456-site-<YYYYMMDD-HHMMSS>-<label>/  (kept: .keep marker)
set -euo pipefail
export PATH="$HOME/.orbstack/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
L="${1:?label}"; A=/Users/<USER>/apps; S=$(date +%Y%m%d-%H%M%S); D=$A/t456-site/backups/t456-site-$S-$L; mkdir -p "$D"
tar -C $A -czf "$D/t456-site.tgz" --exclude='t456-site/backups' --exclude='t456-site/*.tgz' --exclude='t456-site/app-pre-*' --exclude='t456-site/data/members.db.bak-*' --exclude='*/__pycache__' t456-site
sqlite3 $A/t456-site/data/members.db ".backup '$D/members.db'"
tar -C $A -czf "$D/t456-scouts.tgz" --exclude='t456-scouts/data-backup-*' --exclude='t456-scouts/backups' --exclude='*/__pycache__' t456-scouts
cp -p $A/raspberry-pi-hub/Caddyfile "$D/Caddyfile"; cp -p $A/raspberry-pi-hub/compose.yml "$D/compose.yml"
I=$(docker inspect t456-scouts --format '{{.Image}}'); echo "$I" > "$D/t456-scouts.image"; docker tag "$I" "t456-scouts-snapshot:$S"; echo "t456-scouts-snapshot:$S" > "$D/t456-scouts.image-tag"
docker inspect t456-site --format '{{.Image}}' > "$D/t456-site.image"; touch "$D/.keep"
(cd "$D" && shasum -a 256 t456-site.tgz t456-scouts.tgz members.db Caddyfile compose.yml > SHA256SUMS)
echo "$D"
