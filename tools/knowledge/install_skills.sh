#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
root="$PWD"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p .claude/skills/licenses .agents/skills
install_skills() {
  local repo="$1" ref="$2"; shift 2
  local dir="$tmp/${repo//\//_}"
  git init -q "$dir"
  git -C "$dir" remote add origin "https://github.com/$repo.git"
  git -C "$dir" fetch -q --depth=1 origin "$ref"
  git -C "$dir" checkout -q --detach FETCH_HEAD
  git -C "$dir" rev-parse HEAD
  cp "$dir/LICENSE" "$root/.claude/skills/licenses/${repo//\//_}.txt"
  for name in "$@"; do
    test -f "$dir/skills/$name/SKILL.md"
    mkdir -p "$root/.claude/skills/$name"
    cp -a "$dir/skills/$name/." "$root/.claude/skills/$name/"
  done
}
install_skills obra/superpowers 22f0b463e7a5e579904dd6211a520321035526f7 using-superpowers brainstorming writing-plans executing-plans requesting-code-review finishing-a-development-branch receiving-code-review dispatching-parallel-agents using-git-worktrees subagent-driven-development systematic-debugging test-driven-development verification-before-completion
install_skills flutter/agent-plugins ff6d472ee66dbed566c4500edee460c94fde0a02 dart-run-static-analysis dart-fix-runtime-errors flutter-add-integration-test flutter-add-widget-preview
install_skills ariaramin/flutter-skills 17d516b0c3a035a37f188f5abf79d0a477715110 flutter-animations-production-engineering flutter-motion-engineering flutter-design-system-from-design-md flutter-performance-jank-optimization
install_skills Graphify-Labs/graphify v0.9.121 graphify
# Existing Ponytail, UI/UX Pro Max, Flutter and project-specific skills remain intact.
for f in .claude/skills/*/SKILL.md; do
  name="$(basename "$(dirname "$f")")"
  if [[ ! -e ".agents/skills/$name" && ! -L ".agents/skills/$name" ]]; then
    ln -s "../../.claude/skills/$name" ".agents/skills/$name"
  fi
  test -f ".agents/skills/$name/SKILL.md"
done
