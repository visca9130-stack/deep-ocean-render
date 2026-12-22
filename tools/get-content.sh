#!/usr/bin/env bash
# Clone the private content repo (read-only deploy key) into ./content
set -euo pipefail
mkdir -p ~/.ssh && chmod 700 ~/.ssh
printf '%s\n' "$CONTENT_SSH_KEY" > ~/.ssh/content && chmod 600 ~/.ssh/content
ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts 2>/dev/null
ref=$(jq -r '.ref // "main"' "$RUNNER_TEMP/ticket.json")
GIT_SSH_COMMAND="ssh -i ~/.ssh/content -o IdentitiesOnly=yes" \
  git clone -q --depth 1 --branch "$ref" git@github.com:visca9130-stack/deep-ocean.git content
rm -f ~/.ssh/content
# narration files bigger than 50 MB are committed as .partN pieces: join them
find content -name '*.part0' | while read -r p; do base="${p%.part0}"; cat "$base".part* > "$base"; rm -f "$base".part*; done
echo "content ready"
