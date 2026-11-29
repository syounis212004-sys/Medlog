# Medlog / Sharq Med — Graphify-first project navigation

Authoritative Flutter source is inside `medlog.zip` (see release workflow). Graph paths starting with `source/` refer to paths relative to the Flutter root inside the archive, not tracked source files. Resolve exact archive paths via `graphify-out/MEDLOG_MANIFEST.json`.

Before any codebase exploration, check the manifest ZIP SHA-256 against the current archive. If missing or stale, run the knowledge workflow or install `graphifyy[sql]==0.9.121` and run `python tools/knowledge/build_graph.py`. Use the official skill (`graphify install --project --platform codex`; use the appropriate platform for other agents). Never claim an outdated map is current.

1. Query first: `graphify query "specific component or question" --budget 900`.
2. Use `graphify explain "symbol"` and `graphify path "source" "target"` for focused navigation. Disambiguate duplicate names by path.
3. Read only relevant source files and tests after the graph identifies them; verify actual code, data contracts, and runtime behavior before modifying. Never treat static relationships as complete runtime proof.
4. Do not dump the entire graph JSON or report into model context. Use bounded queries, the interactive HTML, and small parsed aggregates.
5. Rebuild and validate the graph after the authoritative ZIP changes; use the current Actions artifact if the committed snapshot predates the ZIP. The knowledge branch persists its validated graph. Main workflow runs upload a fresh artifact but do not auto-commit to main.
6. Preserve release/signing workflows, local data, library packs and medical content. Knowledge-only changes must not publish or rebuild the APK. Do not expose signing material, credentials, patient data or private files.

The code-only Graphify CLI does not semantically index medical books or binary images. It cannot guarantee every dynamic Dart relationship; inspect targeted source when needed.
