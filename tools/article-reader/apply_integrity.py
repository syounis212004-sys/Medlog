"""Stage the first reader integrity fixes on the verified source, not the live release."""
import argparse
import hashlib
import zipfile
from pathlib import Path

BASE_SHA = "92f3b3c3ae6a44f003a31da696d9bf2466dbc92926759c7f74df79e397e81303"
TEST = "test/article_content_integrity_test.dart"


def verify_base(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != BASE_SHA:
        raise RuntimeError("Unexpected source archive; re-review before applying fixes")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("Expected exactly one source anchor")
    return text.replace(old, new, 1)


def apply(root, archive):
    verify_base(archive)
    parser = root / "lib/book_text.dart"
    tidy = root / "lib/book_tidy.dart"
    lib_text = root / "lib/lib_text.dart"
    screen = root / "lib/screens_article.dart"
    with zipfile.ZipFile(archive) as z:
        for path in (parser, tidy, lib_text, screen):
            if path.read_bytes() != z.read(path.relative_to(root).as_posix()):
                raise RuntimeError(f"Unexpected extracted source: {path}")
    original = parser.read_text(encoding="utf-8")
    start = original.index("  var lines = [for (final l in text.split")
    end = original.index("  // are the lines wrapped", start)
    updated = replace_once(original, original[start:end], """  // Repeated clinical lines may belong to different contexts. Never deduplicate them.
  // Without page metadata, a standalone number may be a clinical value.
  final lines = [for (final l in text.split('\\n')) l.trimRight()];

""")
    # No extraction metadata can distinguish a page number from a clinical value.
    updated = replace_once(updated, "final RegExp _pageNo = RegExp(r'^(page\\s+)?\\d{1,4}$', caseSensitive: false);\n", "")
    # Hard hyphens can carry clinical meaning; preserve them at line breaks.
    updated = replace_once(updated, "body.substring(0, body.length - 1) + n", "body + n")
    updated = replace_once(updated, "buf.substring(0, buf.length - 1) + s; // word split by the line end", "buf + s; // preserve an ambiguous hard hyphen")
    start = updated.index("/// A long paragraph cut at sentence ends")
    end = updated.index("final RegExp _emphasis", start)
    updated = replace_once(updated, updated[start:end], """/// Preserve the original paragraph; Flutter wraps it at the available width.
List<String> splitLongParagraph(String text, {int max = 330, int minLong = 420}) => [text];

""")
    # Keep every source block visible and parse only when the source text changes.
    updated = replace_once(updated, "import 'i18n.dart';\n", "")
    updated = replace_once(updated, """  static const int _firstPart = 10;
  bool _all = false;""", """  late List<BookBlock> _blocks = parseBookText(widget.text);

  @override
  void didUpdateWidget(covariant BookBody oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.text != widget.text) _blocks = parseBookText(widget.text);
  }""")
    start = updated.index("    // paragraphs become short blocks;")
    end = updated.index("    Widget wrap(", start)
    updated = replace_once(updated, updated[start:end], """    final shown = _blocks;
    bool hit(String t) => focus.isNotEmpty && normQuote(t).contains(focus);
""")
    start = updated.index("        if (cut)\n")
    end = updated.index("      ]),", start)
    updated = replace_once(updated, updated[start:end], "")
    updated = replace_once(updated, """/// One section of a book: the blocks of [parseBookText], long paragraphs cut into short blocks, the sentence being
/// looked for highlighted. A long section shows its first part and a button for the rest.""", """/// One complete book section; the source blocks remain visible in their original order.""")
    # Explicit headings are unambiguous source formatting; do not infer their level
    # from casing or absorb them into a preceding paragraph, list or margin note.
    updated = replace_once(updated, "final RegExp _sentenceEnd", r"""final RegExp _explicitHeading = RegExp(r'^(#{1,4})\s+(\S.*)$');
final RegExp _sentenceEnd""")
    updated = replace_once(updated, """bool _looksHeading(String s, String? next) {
  if (s.length""", """bool _looksHeading(String s, String? next) {
  if (_explicitHeading.hasMatch(s)) return true;
  if (s.length""")
    updated = replace_once(updated, "    final kf = _keyFactRe.firstMatch(s);", """    final heading = _explicitHeading.firstMatch(s);
    if (heading != null) {
      flush();
      blocks.add(BookBlock(BookKind.heading, heading.group(2)!, level: heading.group(1)!.length));
      continue;
    }
    final kf = _keyFactRe.firstMatch(s);""")
    margin_boundary = "if (n.isEmpty || _isMarker(n) || _bulletRe.hasMatch(n) || _isTableLine(lines[i + 1])) break;"
    if updated.count(margin_boundary) != 2:
        raise RuntimeError("Expected two margin-note continuation anchors")
    updated = updated.replace(margin_boundary, margin_boundary.replace("_isMarker(n)", "_isMarker(n) || _explicitHeading.hasMatch(n)"))
    updated = replace_once(updated, "blocks.add(BookBlock(BookKind.heading, s));", """final numbered = RegExp(r'^\\d+(?:\\.\\d+)+\\s+').firstMatch(s);
      final level = numbered != null
          ? numbered.group(0)!.trim().split('.').length.clamp(1, 4).toInt()
          : (_isUpperHeading(s) ? 1 : 2);
      blocks.add(BookBlock(BookKind.heading, s, level: level));""")
    updated = replace_once(updated, "  /// Bullets: 0 for a main point, 1 and 2 for what is written under it (taken from the indentation of the page).", """  /// Headings: 1–4. Bullets: 0 for a main point, 1 and 2 for nested items.""")
    updated = replace_once(updated, """            BookKind.heading => Padding(
                padding: const EdgeInsets.only(top: 10, bottom: 6),
                child: m.Text(b.text, textAlign: align, style: theme.textTheme.titleSmall?.copyWith(fontSize: (theme.textTheme.titleSmall?.fontSize ?? 14) * widget.scale, fontWeight: FontWeight.w800, color: cs.primary, height: 1.35)),
              ),""", """            BookKind.heading => Padding(
                padding: EdgeInsets.only(top: b.level <= 1 ? 14 : 10),
                child: wrap(
                  Semantics(
                    header: true,
                    child: m.Text(b.text, textAlign: align,
                      style: bodyStyle.copyWith(
                        fontSize: fs * (b.level <= 1 ? 1.35 : b.level == 2 ? 1.2 : b.level == 3 ? 1.1 : 1.0),
                        fontWeight: FontWeight.w700,
                        color: cs.primary,
                        height: 1.35)),
                  ),
                  hit(b.text), bottom: 6),
              ),""")

    # Choose direction per rendered block, with the section as fallback for
    # numeric-only or punctuation-only blocks. Keep directional list padding.
    updated = replace_once(updated, "    final align = rtl ? TextAlign.right : TextAlign.left;\n", "")
    updated = replace_once(updated, """    return Directionality(
      textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        for (final (k, b) in shown.indexed)
          switch (b.kind) {""", r"""    Widget buildBlock(int k, BookBlock b) {
      final content = [b.text, ...b.lines].join(' ');
      final blockRtl = RegExp(r'[A-Za-z\u0600-\u06FF]').hasMatch(content)
          ? _mostlyArabic(content)
          : rtl;
      final align = blockRtl ? TextAlign.right : TextAlign.left;
      return Directionality(
        textDirection: blockRtl ? TextDirection.rtl : TextDirection.ltr,
        child: switch (b.kind) {""")
    updated = replace_once(updated, """            BookKind.para => wrap(m.Text.rich(TextSpan(children: emphasisSpans(b.text, bodyStyle, cs.primary, dim: cs.onSurface.withAlpha(225))), textAlign: align), hit(b.text)),
          },
      ]),
    );""", """            BookKind.para => wrap(m.Text.rich(TextSpan(children: emphasisSpans(b.text, bodyStyle, cs.primary, leadFirst: false)), textAlign: align), hit(b.text)),
          },
      );
    }
    return Directionality(
      textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        for (final (k, b) in shown.indexed) buildBlock(k, b),
      ]),
    );""")
    # A search match can occur in the continuation of a margin note.
    updated = updated.replace("hit(b.text)", "hit([b.text, ...b.lines].join(' '))")
    # Constrain the reading line on wide windows without clipping narrow screens.
    updated = replace_once(updated, """    return Directionality(
      textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        for (final (k, b) in shown.indexed) buildBlock(k, b),
      ]),
    );""", """    return Align(
      alignment: Alignment.topCenter,
      heightFactor: 1,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 740),
        child: Directionality(
          textDirection: rtl ? TextDirection.rtl : TextDirection.ltr,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            for (final (k, b) in shown.indexed) buildBlock(k, b),
          ]),
        ),
      ),
    );""")
    original_screen = screen.read_text(encoding="utf-8")
    # Include the existing 16px side padding in the 772px outer viewport so
    # article headings, cards, images and tables share the 740px reading column.
    updated_screen = replace_once(original_screen, """                    child: ListView(
                      controller: _scroll,
                      padding: const EdgeInsets.fromLTRB(16, 4, 16, 40),
                      children: _children(context, a, p, theme),
                    ),""", """                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 772),
                        child: ListView(
                          controller: _scroll,
                          padding: const EdgeInsets.fromLTRB(16, 4, 16, 40),
                          children: _children(context, a, p, theme),
                        ),
                      ),
                    ),""")
    original_lib = lib_text.read_text(encoding="utf-8")
    # Only protect dotted clinical abbreviations immediately before a parenthetical
    # expansion; a genuine sentence after an abbreviation must remain separate.
    anchor = r"      .replaceAllMapped(RegExp(r'(\d)\.(\d)')"
    clinical = r"""      .replaceAllMapped(RegExp(r'\b(i\.v|i\.m|p\.o|s\.c|s\.q|b\.i\.d|t\.i\.d|q\.i\.d|p\.r\.n|q\.d|q\.o\.d)\.(?=\s+\()', caseSensitive: false), (m) => '${m[1]}\u0001')
"""
    updated_lib = replace_once(original_lib, anchor, clinical + anchor)
    original_tidy = tidy.read_text(encoding="utf-8")
    tail = original_tidy.index("LibArticle tidyBookArticle(")
    new_tidy = """import 'library.dart';

const String kMarginHeading = 'Key facts and margin notes';

/// Extraction does not provide reliable duplicate or continuation metadata.
/// Keep source order, text and tables; do not merge clinical contexts.
List<LibSection> tidyBookSections(List<LibSection> src) => [...src];

""" + original_tidy[tail:]
    parser.write_text(updated, encoding="utf-8")
    tidy.write_text(new_tidy, encoding="utf-8")
    lib_text.write_text(updated_lib, encoding="utf-8")
    screen.write_text(updated_screen, encoding="utf-8")


def pack(root, archive, output):
    verify_base(archive)
    if output.resolve() == archive.resolve():
        raise RuntimeError("Refusing to overwrite the authoritative source")
    changed = {"lib/book_text.dart", "lib/book_tidy.dart", "lib/lib_text.dart", "lib/screens_article.dart"}
    with zipfile.ZipFile(archive) as old, zipfile.ZipFile(output, "w") as new:
        for entry in old.infolist():
            payload = (root / entry.filename).read_bytes() if entry.filename in changed else old.read(entry)
            new.writestr(entry, payload)
        if TEST not in old.namelist():
            new.write(root / TEST, TEST, compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(output) as z:
        if z.testzip() is not None:
            raise RuntimeError("Candidate archive failed integrity check")
    print("Candidate SHA-256:", hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["apply", "pack"])
    p.add_argument("root", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if args.action == "apply":
        apply(args.root, args.archive)
    else:
        if args.output is None:
            p.error("--output is required for pack")
        pack(args.root, args.archive, args.output)
