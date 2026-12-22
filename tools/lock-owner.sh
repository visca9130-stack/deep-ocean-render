#!/usr/bin/env bash
# lock-owner.sh <file> <outdir> : AES-256 with a random key; key sealed with video_public.pem. Only the owner can open it.
set -euo pipefail
in="$1"; out="$2"; mkdir -p "$out"; umask 077
k=$(openssl rand -hex 32); printf '%s' "$k" > "$RUNNER_TEMP/vk"
sha256sum "$in" | cut -d' ' -f1 > "$out/video.sha256"
openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass "file:$RUNNER_TEMP/vk" -in "$in" -out "$out/video.bin"
openssl pkeyutl -encrypt -pubin -inkey video_public.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 -in "$RUNNER_TEMP/vk" -out "$out/key.bin"
rm -f "$RUNNER_TEMP/vk"
