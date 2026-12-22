#!/usr/bin/env bash
# If the ticket names a prep run, unpack its locked media into ./content.
# Files already committed in the content repo win (--skip-old-files), so a re-edited timeline is never overwritten.
set -euo pipefail
id=$(jq -r '.prep_run // empty' "$RUNNER_TEMP/ticket.json")
[ -z "$id" ] && { echo "no prep"; exit 0; }
gh run download "$id" -R "$GITHUB_REPOSITORY" -n prep -D "$RUNNER_TEMP/prep"
openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -pass env:CHUNK_KEY -in "$RUNNER_TEMP/prep/prep.tar.enc" \
  | tar -x -C content --skip-old-files
rm -rf "$RUNNER_TEMP/prep"
echo "prep media added"
