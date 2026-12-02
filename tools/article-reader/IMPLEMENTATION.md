# Structured article reader — implementation ledger

- U00: Existing RED workflow run 46816382844 verified the source archive SHA-256, queried pinned Graphify and ran baseline analysis/tests. Three regression markers reproduced (0/4 repeated warnings, 1/2 margin notes, 2/3 sections).
- U02/U03 first candidate: remove frequency-based line deletion and heuristic section merging/reordering. Keep the public tidy API and return a new list in original order. Existing numeric-line cleanup remains for a separate test-first task.
- Ruling: no attempt to infer list continuations without source metadata. This may expose extraction artifacts previously hidden; that is safer than silently losing medical content. Review real Davidson data before release.
- The original authoritative archive is unchanged in this commit. Preflight applies fixes to an extracted copy, requires RED then GREEN and full analysis/tests, and uploads the source candidate only on success.
- U01, remaining U02/U03, U04–U09: not complete. Do not merge/publish this partial candidate as a finished update. No new signing configuration or dependencies.
- Review: author self-review of the two source functions and three regression tests only; independent review and real-device performance checks outstanding.

## 2026-12-02 — reader presentation / find coverage
- Prior head daa5d40: CI 46828629332 and preflight 46828629338 passed (11 regression markers; candidate only).
- Reviewed actual archive entries book_text.dart and screens_article.dart. Added three tests for mixed-language block direction, key fact continuation matching and full-contrast prose. Candidate patch scopes direction to each block, highlights text in note continuations and avoids dimming ordinary prose. No new dependency or changes to medical data.
- Ruling: keep the full source paragraph at the theme onSurface contrast; explicit clinical emphasis stays. Numeric-only blocks inherit the section direction. Preserve existing preformatted table direction pending the table-specific task.
- Status: new changes staged for RED/GREEN workflow, not verified yet. No release or archive promotion. Device, Davidson, independent review and remaining U04–U09 outstanding.

## 2026-12-02 — R19 reading width candidate
- Verified original `screens_article.dart` and `book_text.dart` from the repository ZIP; existing candidate build and RED/GREEN pipeline remain intact.
- Added a widget regression for the 740 logical-pixel maximum, centered text, narrow phone window, large font and dark theme. The development workflow requires RED before applying the staged patch, then GREEN and full suite.
- Staged a centered max-width prose column and article viewport (772 including 16px padding per side), using native constraints and existing scroll controller. No dependency, schema, updater, signing or production workflow changes.
- Ruling: keep all sections, tables and images in the existing shared viewport; do not introduce a second reader. Narrow windows keep existing side padding. The wide/narrow widget regression is not yet executed, and article integration/device checks are outstanding.
- Status: candidate only. U04/R19 partial; remaining U04–U09 and release gates outstanding. Do not publish as final.
