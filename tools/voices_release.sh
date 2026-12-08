#!/usr/bin/env bash
# Publish this machine's progress and audio on GitHub (2026-12-08), for another machine to take them with
# tools/voices_pull.sh and for players to download them:
#   1. no loop writing audio may run;
#   2. data/game_voices.lua and data/index.lua made again, then tools/check.sh;
#   3. the registries (data/voices.json, data/zones/**) committed if they changed, main pushed;
#   4. the two archives built (tools/package_addon.ts: the addon, and the voices AllianceEpique_Voix);
#   5. the GitHub release of the TOC's version (v<version>) created with both, or, if it exists, its archives replaced
#      (a voices refresh within a version: same tag, new files).
# Pushes go over HTTPS with gh's login (an SSH key with a passphrase cannot be typed in a non-interactive shell).
#   tools/voices_release.sh [--dry-run] [--notes FILE]   (--notes: release notes of a new release; else a short text)
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=cotcotquedec/alliance-epique
DRY=0
NOTES=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --notes) NOTES="$2"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

GIT_ID=(-c user.name="$(git config user.name || echo 'Julien H.')"
        -c user.email="$(git config user.email || echo 'cotcotquedec@users.noreply.github.com')")
GH_GIT=(-c credential.helper= -c "credential.helper=!gh auth git-credential")

for loop in voices readings dialogues elise books; do
  if pgrep -f "tools[.]loop run $loop" >/dev/null; then
    echo "the $loop loop is running: wait for it to finish" >&2
    exit 1
  fi
done
command -v node >/dev/null || { echo "node missing (22.6 or later)" >&2; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "gh is not logged in: gh auth login" >&2; exit 1; }

VERSION=$(sed -n 's/^## Version:[[:space:]]*\([^[:space:]]*\).*/\1/p' addon/ForeverSpeech/ForeverSpeech.toc)
TAG="v$VERSION"
echo "== version $VERSION (release $TAG)"

echo "== generated files of the addon"
.venv/bin/python -m pipeline.game_voices
.venv/bin/python -m pipeline.build_index

echo "== checks"
tools/check.sh >/dev/null || { echo "tools/check.sh fails: nothing published" >&2; exit 1; }

echo "== registries"
git "${GH_GIT[@]}" fetch -q "https://github.com/$REPO.git" "+refs/heads/main:refs/remotes/origin/main"
if [[ $(git rev-list --count HEAD..origin/main) -gt 0 ]]; then
  echo "main is behind origin/main: git pull --ff-only first" >&2
  exit 1
fi
if [[ -n $(git status --porcelain -- data/voices.json data/zones) ]]; then
  if [[ $DRY == 1 ]]; then
    echo "(dry run) would commit: $(git status --porcelain -- data/voices.json data/zones | wc -l) registry files"
  else
    git add data/voices.json data/zones
    git "${GIT_ID[@]}" commit -q -m "Registries of $(hostname -s) on $(date +%F): voices, readings, dialogues" \
      -m "Committed by tools/voices_release.sh before packaging."
  fi
fi
if [[ $DRY == 0 ]]; then
  git "${GH_GIT[@]}" push -q "https://github.com/$REPO.git" HEAD:main
  git "${GH_GIT[@]}" fetch -q "https://github.com/$REPO.git" "+refs/heads/main:refs/remotes/origin/main"
fi

echo "== archives"
if [[ $DRY == 1 ]]; then
  node tools/package_addon.ts --dry-run
  exit 0
fi
node tools/package_addon.ts
ADDON_ZIP=$(ls -t dist/AllianceEpique-"$VERSION"-*.zip | grep -v -- -audio- | head -1)
AUDIO_ZIP=$(ls -t dist/AllianceEpique-audio-"$VERSION"-*.zip | head -1)

echo "== release $TAG"
if gh release view "$TAG" -R "$REPO" >/dev/null 2>&1; then
  # a voices refresh: the archives of this version are replaced (their names carry the date)
  for old in $(gh release view "$TAG" -R "$REPO" --json assets --jq '.assets[].name' | grep '^AllianceEpique-'); do
    gh release delete-asset "$TAG" "$old" -R "$REPO" -y
  done
  gh release upload "$TAG" "$ADDON_ZIP" "$AUDIO_ZIP" -R "$REPO"
else
  if [[ -z $NOTES ]]; then
    NOTES=$(mktemp)
    printf 'Alliance Épique %s. Installation et mise à jour : voir le [README](https://github.com/%s#readme).\n' \
      "$VERSION" "$REPO" > "$NOTES"
  fi
  gh release create "$TAG" -R "$REPO" --target "$(git rev-parse HEAD)" --title "Alliance Épique $VERSION" \
    --notes-file "$NOTES" "$ADDON_ZIP" "$AUDIO_ZIP"
fi
gh release view "$TAG" -R "$REPO" --json url,assets --jq '.url, (.assets[] | "  " + .name + " " + (.size | tostring))'
