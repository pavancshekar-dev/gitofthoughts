#!/usr/bin/env bash
# Install the GitOfThoughts skill for Claude Code.
#   ./skill/install.sh           -> user-level  (~/.claude/skills/)
#   ./skill/install.sh --project -> project-level (./.claude/skills/ of $PWD)
set -e
SRC="$(cd "$(dirname "$0")/gitofthoughts" && pwd)"
if [ "$1" = "--project" ]; then
  DEST="$PWD/.claude/skills/gitofthoughts"
else
  DEST="$HOME/.claude/skills/gitofthoughts"
fi
mkdir -p "$(dirname "$DEST")"
ln -sfn "$SRC" "$DEST"
echo "Linked skill: $DEST -> $SRC"
echo "Restart Claude Code (or /reload) and invoke /gitofthoughts."
