# Medlog / Sharq Med — Graphify-first project navigation

Authoritative Flutter source is inside `medlog.zip` (see release workflow). Graph paths starting with `source/` refer to paths relative to the Flutter root inside the archive, not tracked source files. Resolve exact archive paths via `graphify-out/MEDLOG_MANIFEST.json`.

Before any codebase exploration, check the manifest ZIP SHA-256 against the current archive. If missing or stale, run the knowledge workflow or install `graphifyy[sql]==0.9.121` and run `python tools/knowledge/build_graph.py`. Use the official skill (`graphify install --project --platform codex`; use the appropriate platform for other agents). Never claim an outdated map is current.

1. Query first: `graphify query "specific component or question" --budget 900`.
2. Use `graphify explain "symbol"` and `graphify path "source" "target"` for focused navigation. Disambiguate duplicate names by path.
3. Read only relevant source files and tests after the graph identifies them; verify actual code, data contracts, and runtime behavior before modifying. Never treat static relationships as complete runtime proof.
4. Do not dump the entire graph JSON or report into model context. Use bounded queries, the interactive HTML, and small parsed aggregates.
5. Rebuild and validate the graph after the authoritative ZIP changes; use the current Actions artifact if the committed snapshot predates the ZIP. The main workflow automatically publishes verified graph outputs directly to main.
6. Preserve release/signing workflows, local data, library packs and medical content. Knowledge-only changes must not publish or rebuild the APK. Do not expose signing material, credentials, patient data or private files.

The code-only Graphify CLI does not semantically index medical books or binary images. It cannot guarantee every dynamic Dart relationship; inspect targeted source when needed.

## Mandatory skill gate for every update

Canonical skill directory: `.claude/skills/`; cross-agent aliases: `.agents/skills/`. Read the actual local SKILL.md, not just the name. If missing, run `bash tools/knowledge/install_skills.sh` first. Do not execute third-party helper scripts without review. Project rules and user requirements override generic advice.

- Every coding task: load `using-superpowers`, `ponytail` (full mode), and `graphify` before exploration. Apply the smallest complete solution, not shortcuts.
- New feature: `brainstorming`, `writing-plans`; implementation: `executing-plans`, `test-driven-development`; bug or build failure: `systematic-debugging`, reproduce and find root cause before fix.
- Every completed change: `ponytail-review`, `requesting-code-review`, `verification-before-completion` and actual targeted tests/analyze; whole repository audits: `ponytail-audit`. If independent reviewers are unavailable, disclose and self-review.
- UI/UX: `ui-ux-pro-max` (Flutter stack), `android-design` (principles only), `flutter-build-responsive-layout`, `flutter-fix-layout-issues`, `flutter-design-system-from-design-md`, `flutter-add-widget-test`. Preserve existing design tokens, Cairo, Arabic/English RTL/LTR, dark/light mode, accessible clinical workflows and real screens.
- Motion: `medlog-motion-guidance` (project policy wins), `flutter-animations-production-engineering`, `flutter-motion-engineering`. Native Flutter APIs, reduced motion, profile jank, no new runtime animation packages without approval; never delay medical warnings.
- Performance: `flutter-performance-jank-optimization`; Dart errors: `dart-run-static-analysis`, `dart-fix-runtime-errors`; integration: `flutter-add-integration-test` when applicable.
- Before release report actual skills loaded, tests and residual risks. Never silently skip or claim checks that did not run.
- No APK build for skill/graph-only changes. Preserve source and signing. Build the signed APK on source/signing changes or manual dispatch.

Upstream sources are pinned in `tools/knowledge/install_skills.sh`; existing Ponytail and UI/UX Pro Max remain in the canonical directory. The map is not proof of runtime behavior.
