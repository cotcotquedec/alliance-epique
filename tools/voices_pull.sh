#!/usr/bin/env bash
# Take another machine's progress and audio from GitHub (2026-12-08; published there by tools/voices_release.sh) into
# this project folder, the one the game reads (tools/link_addon.sh):
#   1. git pull --ff-only (the registries: data/voices.json, data/zones/**);
#   2. the voices archive of the latest release (or --tag vX.Y.Z) downloaded, and its audio merged into
#      addon/ForeverSpeech/audio/: its files added or replaced, every other file kept (Elise's lines made here stay);
#   3. data/index.lua made again from the registries.
# Then restart the game fully (a replaced .ogg is heard only after a restart, S2). With the project folder linked into
# AddOns, do not install AllianceEpique_Voix there too: the addon would read every file from that folder instead.
# The FLAC masters and model voices stay on the machine that made them (needed only to generate or re-encode).
#   tools/voices_pull.sh [--tag vX.Y.Z] [--no-pull]
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
REPO=cotcotquedec/alliance-epique
TAG=""
PULL=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --tag) TAG="$2"; shift ;;
    --no-pull) PULL=0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

for loop in voices readings dialogues elise books; do
  if pgrep -f "tools[.]loop run $loop" >/dev/null; then
    echo "the $loop loop is running: wait for it to finish" >&2
    exit 1
  fi
done
gh auth status >/dev/null 2>&1 || { echo "gh is not logged in: gh auth login" >&2; exit 1; }

if [[ $PULL == 1 ]]; then
  echo "== git pull"
  git -c credential.helper= -c "credential.helper=!gh auth git-credential" \
    pull --ff-only "https://github.com/$REPO.git" main
fi

[[ -n $TAG ]] || TAG=$(gh release view -R "$REPO" --json tagName --jq .tagName)
echo "== voices of $TAG"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
gh release download "$TAG" -R "$REPO" -p 'AllianceEpique-audio-*.zip' -D "$WORK/zip"
ZIP=$(ls "$WORK"/zip/*.zip)
mkdir -p "$WORK/out"
unzip -q "$ZIP" 'AllianceEpique_Voix/audio/*' -d "$WORK/out"
SRC="$WORK/out/AllianceEpique_Voix/audio"
DST="$ROOT/addon/ForeverSpeech/audio"
mkdir -p "$DST"
added=0; replaced=0; same=0
while IFS= read -r -d '' f; do
  rel=${f#"$SRC"/}
  if [[ ! -e "$DST/$rel" ]]; then
    added=$((added + 1))
  elif cmp -s "$f" "$DST/$rel"; then
    same=$((same + 1)); continue
  else
    replaced=$((replaced + 1))
  fi
  mkdir -p "$(dirname "$DST/$rel")"
  cp "$f" "$DST/$rel"
done < <(find "$SRC" -type f -name '*.ogg' -print0)
echo "audio: $added added, $replaced replaced, $same unchanged (files of this machine not in the archive are kept)"

echo "== index"
.venv/bin/python -m pipeline.build_index

echo "done. Restart the game fully to hear the new and replaced files."
echo "If AllianceEpique_Voix is installed in the game's AddOns folder, remove it: the addon would read it instead."
