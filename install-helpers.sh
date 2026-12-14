#!/bin/sh
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc -O2 -Wall -Wextra -Werror helpers/game-input.c -o "$tmp/game-input"
dir=/usr/local/libexec/mochi-atelier
sudo install -d -o root -g root -m 755 "$dir"
sudo install -o root -g root -m 755 helpers/cpu-limit "$tmp/game-input" "$dir/"
