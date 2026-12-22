#!/usr/bin/env bash
# Decrypt the sealed ticket ($TICKET) into $RUNNER_TEMP/ticket.json. Never prints it.
set -euo pipefail
umask 077
T="$RUNNER_TEMP"
printf '%s\n' "$ENGINE_PRIVATE_KEY" > "$T/engine.pem"
ek="${TICKET%%.*}"; body="${TICKET#*.}"
printf '%s' "$ek" | base64 -d > "$T/ek.bin"
openssl pkeyutl -decrypt -inkey "$T/engine.pem" -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 -in "$T/ek.bin" -out "$T/k"
printf '%s' "$body" | base64 -d | openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass "file:$T/k" > "$T/ticket.json"
rm -f "$T/engine.pem" "$T/ek.bin" "$T/k"
[ "$(jq -r .repo "$T/ticket.json")" = "deep-ocean" ] || { echo "ticket rejected"; exit 1; }
echo "ticket opened"
