#!/bin/bash
# ==============================================================================
# Gridiron Live — Auto-sync changes to GitHub
# Usage:
#   ./sync.sh              (auto-commits and pushes any modified/added files)
#   ./sync.sh "custom msg" (uses custom commit message)
# ==============================================================================

set -e
REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$REPO_DIR"

STATUS=$(git status --porcelain)

if [ -n "$STATUS" ]; then
    echo "📦 Changes detected in repository:"
    git status -s
    git add -A
    MSG="${1:-Update $(date '+%Y-%m-%d %H:%M:%S')}"
    git commit -m "$MSG"
    echo "🚀 Pushing to GitHub (origin main)..."
    git push origin main
    echo "✅ Successfully synced and sustained changes on GitHub!"
else
    echo "✨ Working tree is clean. Already in sync with GitHub."
fi
