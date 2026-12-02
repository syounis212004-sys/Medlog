"""Stage the hybrid reader candidate from the exact known base; never publish."""
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from copy import copy
from pathlib import Path

BASE = "e5770f3710c73ccd3b3295b1b2c290bd69786874fc66854533f4077cacd315dc"
SOURCE = "lib/screens_article.dart"
TEST = "test/article_reader_navigation_test.dart"
BOOK = "lib/book_text.dart"
INTEGRITY = "test/article_content_integrity_test.dart"
COMPLETION = (SOURCE, TEST, BOOK, "lib/data.dart", "lib/i18n_ar.dart", "pubspec.yaml")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one source anchor: {old[:100]!r}")
    return text.replace(old, new, 1)


def patch_source(text):
    text = replace_once(text,
        "  final _sourceRows = <String, int>{};",
        "  final _sourceRows = <String, int>{};\n"
        "  final _sourceOpen = <String>{};")
    text = replace_once(text,
        "    _source = rows;\n    _searchable =",
        "    _source = rows;\n"
        "    _sourceOpen.clear();\n"
        "    if (rows.isNotEmpty) _sourceOpen.add(rows.first.section);\n"
        "    _searchable =")
    text = replace_once(text, """  void _jumpSource(String id, {bool animate = true, double alignment = 0.04}) =>
      _jumpWhenBuilt(() => _sourceRows[id], animate: animate, alignment: alignment);""",
        """  void _jumpSource(String id, {bool animate = true, double alignment = 0.04}) {
    final target = _source.where((row) => row.id == id).firstOrNull;
    if (target == null || !mounted) return;
    if (!_sourceOpen.contains(target.section)) {
      setState(() => _sourceOpen.add(target.section));
    }
    _jumpWhenBuilt(() => _sourceRows[id], animate: animate, alignment: alignment);
  }""")
    text = replace_once(text,
        "      for (final row in _source) if (row.table == null || store.libShowTables) row,",
        """      for (final row in _source)
        if ((row.sectionStart || _sourceOpen.contains(row.section)) &&
            (row.table == null || store.libShowTables)) row,""")
    text = replace_once(text, """    final first = _source.firstOrNull;
    if (marker >= 0 && titleRow != null && first?.heading == article.title) {
      _sourceRows[first!.id] = titleRow;
    }
""", "")
    start = text.index("      final heading = row.heading!;\n      final sectionImages = _imagesAt(row);")
    end = text.index("\n    }\n    return ColoredBox(", start)
    text = text[:start] + """      final heading = row.heading!;
      final sectionImages = _imagesAt(row);
      child = _SecCard(
        title: heading,
        titleKey: identical(row, _source.first) ? const ValueKey('lead_heading') : null,
        literal: true,
        titleDirection: textDirection,
        titleStyle: theme.textTheme.titleMedium?.copyWith(
          fontSize: ((theme.textTheme.titleMedium?.fontSize ?? 16) +
              (4 - row.level) * 1.2) * scale,
          color: color.primary, fontWeight: FontWeight.w800,
        ),
        icon: Icons.menu_book_outlined,
        accent: active ? color.tertiary : null,
        tint: active,
        open: _sourceOpen.contains(row.section),
        onToggle: () => setState(() {
          if (!_sourceOpen.remove(row.section)) _sourceOpen.add(row.section);
        }),
        child: sectionImages.isEmpty ? null :
          _ImgStrip(images: sectionImages, all: _imgList, height: 150),
      );""" + text[end:]
    text = replace_once(text,
        "        return _renderSource(source[index - marker], article);",
        "        return _renderSource(source[index - marker]);")
    text = replace_once(text,
        "  Widget _renderSource(_ReadingBlock row, LibArticle article) {",
        "  Widget _renderSource(_ReadingBlock row) {")
    text = replace_once(text,
        "  final bool literal;\n  final String title;\n  final IconData icon;",
        "  final bool literal;\n  final String title;\n  final Key? titleKey;\n"
        "  final TextDirection? titleDirection;\n  final TextStyle? titleStyle;\n"
        "  final IconData icon;")
    text = replace_once(text,
        "  final Widget child;\n  const _SecCard({super.key, this.literal = false, required this.title, required this.icon, this.accent, this.tint = false, required this.open, required this.onToggle, required this.child});",
        "  final Widget? child;\n"
        "  const _SecCard({super.key, this.literal = false, required this.title, "
        "this.titleKey, this.titleDirection, this.titleStyle, required this.icon, "
        "this.accent, this.tint = false, required this.open, required this.onToggle, required this.child});")
    text = replace_once(text,
        """              Expanded(child: literal
                  ? m.Text(title, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w800))
                  : Text(title, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w800))),""",
        """              Expanded(child: Semantics(header: true, expanded: open, child: literal
                  ? m.Text(title, key: titleKey, textDirection: titleDirection ?? TextDirection.ltr,
                      textAlign: TextAlign.start,
                      style: titleStyle ?? theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w800))
                  : Text(title, style: titleStyle ?? theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w800)))),""")
    text = replace_once(text, """        AnimatedSize(
          duration: animOn(context) ? const Duration(milliseconds: 220) : Duration.zero,
          curve: Curves.easeOut,
          alignment: Alignment.topCenter,
          child: open ? Padding(padding: const EdgeInsets.fromLTRB(14, 0, 14, 14), child: child) : const SizedBox(width: double.infinity),
        ),""",
        """        if (child != null)
          AnimatedSize(
            duration: animOn(context) ? const Duration(milliseconds: 220) : Duration.zero,
            curve: Curves.easeOut,
            alignment: Alignment.topCenter,
            child: open ? Padding(padding: const EdgeInsets.fromLTRB(14, 0, 14, 14), child: child!) : const SizedBox(width: double.infinity),
          ),""")

    # Existing study tools are reused rather than creating another AI or note store.
    text = replace_once(text,
        "IconButton(tooltip: tr('Contents'), icon: const Icon(Ph.listBullets), onPressed: _openOutline),",
        "IconButton(key: const ValueKey('reader_outline'), tooltip: tr('Contents'), icon: const Icon(Ph.listBullets), onPressed: _openOutline),")
    text = replace_once(text,
        "                MenuAction('ask', tr('Ask about this article'), AppIcons.ai),",
        "                if (Ai.enabled) MenuAction('aitools', tr('Explain with AI'), AppIcons.ai),\n"
        "                MenuAction('ask', tr('Ask about this article'), AppIcons.ai),")
    # Avoid negative heading indentation and leave enough text space on small screens.
    start = text.index("class _OutlineSheet extends StatelessWidget {")
    end = text.index("\n/// Headings of scanned books", start)
    text = text[:start] + """class _OutlineSheet extends StatefulWidget {
  final List<(String, String, int)> rows;
  const _OutlineSheet({required this.rows});

  @override
  State<_OutlineSheet> createState() => _OutlineSheetState();
}

class _OutlineSheetState extends State<_OutlineSheet> {
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final query = normQuote(_query);
    final rows = [
      for (final row in widget.rows)
        if (query.isEmpty || normQuote(row.$2).contains(query)) row,
    ];
    final mq = MediaQuery.of(context);
    return Padding(
      padding: EdgeInsets.only(bottom: mq.viewInsets.bottom),
      child: SafeArea(
        child: SizedBox(
          height: (mq.size.height - mq.viewInsets.bottom) * 0.75,
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
              child: TextField(
                key: const ValueKey('reader_outline_search'),
                onChanged: (value) => setState(() => _query = value),
                decoration: InputDecoration(
                  prefixIcon: const Icon(AppIcons.search),
                  labelText: tr('Contents'),
                ),
              ),
            ),
            Expanded(child: ListView.builder(
              itemCount: rows.length,
              itemBuilder: (context, index) {
                final (id, title, level) = rows[index];
                return ListTile(
                  key: ValueKey('reader_outline_result_$index'),
                  contentPadding: EdgeInsetsDirectional.fromSTEB(
                    16.0 + (level - 1).clamp(0, 3) * 10.0, 0, 16, 0),
                  title: m.Text(title,
                    textDirection: textDirectionFor(title),
                    textAlign: TextAlign.start,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      fontWeight: level <= 1 ? FontWeight.w700 : FontWeight.w400,
                    ),
                  ),
                  onTap: () => Navigator.pop(context, id),
                );
              },
            )),
          ]),
        ),
      ),
    );
  }
}

""" + text[end:]
    # Preserve title/credit and keep long image captions scrollable at large text sizes.
    text = replace_once(text,
        """        Container(
          width: double.infinity,
          color: Colors.black,
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 20),
          child: Directionality(""",
        """        ConstrainedBox(
          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.32),
          child: SingleChildScrollView(
            child: Container(
              width: double.infinity,
              color: Colors.black,
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 20),
              child: Directionality(""")
    text = replace_once(text,
        """              else Text('${im.file} — ${im.credit}', style: theme.textTheme.labelSmall?.copyWith(color: Colors.white70)),
            ]),
          ),
        ),
      ]),""",
        """              else Text('${im.file} — ${im.credit}', style: theme.textTheme.labelSmall?.copyWith(color: Colors.white70)),
                ]),
              ),
            ),
          ),
        ),
      ]),""")

    # Keep all source sections independently collapsible, with one bulk control.
    text = replace_once(text,
        "      if (_showSource) const SizedBox.shrink(key: _sourceMarker),",
        """      if (_showSource && _source.isNotEmpty)
        Align(
          alignment: AlignmentDirectional.centerEnd,
          child: TextButton.icon(
            key: const ValueKey('reader_expand_all'),
            onPressed: () => setState(() {
              final sections = _source.where((row) => row.sectionStart).map((row) => row.section);
              if (_sourceOpen.length == sections.length) {
                _sourceOpen.clear();
              } else {
                _sourceOpen.addAll(sections);
              }
            }),
            icon: const Icon(Ph.caretUpDown),
            label: Text(tr(_sourceOpen.length == _source.where((row) => row.sectionStart).length
                ? 'Collapse all' : 'Expand all')),
          ),
        ),
      if (_showSource) const SizedBox.shrink(key: _sourceMarker),""")
    # Reuse the existing image viewer and saved article-note controller.
    text = replace_once(text,
        "                } else if (v == 'aitools') {",
        """                } else if (v == 'gallery' && _imgList.isNotEmpty) {
                  Navigator.push(context, MaterialPageRoute<void>(builder: (_) =>
                    ImageViewerScreen(images: _imgList, index: 0)));
                } else if (v == 'notes') {
                  await showModalBottomSheet<void>(
                    context: context, isScrollControlled: true, showDragHandle: true,
                    builder: (ctx) => SafeArea(
                      child: Padding(
                        padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.viewInsetsOf(ctx).bottom),
                        child: TextField(
                          controller: _note, minLines: 3, maxLines: 8,
                          onChanged: _onNote,
                          decoration: InputDecoration(labelText: tr('Your notes (kept on this phone)')),
                        ),
                      ),
                    ),
                  );
                } else if (v == 'aitools') {""")
    text = replace_once(text,
        "                MenuAction('blurt', tr('Write what I remember'), Ph.notePencil),",
        """                MenuAction('blurt', tr('Write what I remember'), Ph.notePencil),
                MenuAction('notes', tr('My notes on this article'), AppIcons.notes),
                if (_imgList.isNotEmpty) MenuAction('gallery', tr('Image details'), Icons.photo_library_outlined),""")
    text = replace_once(text,
        "(4 - row.level) * 1.2) * scale,",
        "(4 - row.level.clamp(1, 4)) * 1.2) * scale,")
    return text



def patch_book_text(text):
    # Only explicit labels qualify; the literal clinical text is not changed.
    text = replace_once(text,
        "    Widget buildBlock(int k, BookBlock b) {",
        """    Widget clinicalParagraph(BookBlock b) {
      final paragraph = m.Text.rich(
        TextSpan(children: _readerSpans(b.text, bodyStyle, cs.primary)),
        textAlign: TextAlign.start,
      );
      final label = b.text.trimLeft().split(RegExp(r'[:：]')).first.trim().toLowerCase();
      final kind = switch (label) {
        'warning' || 'caution' || 'تحذير' || 'تنبيه' => 'warning',
        'definition' || 'تعريف' => 'definition',
        'dosage' || 'dose' || 'الجرعة' || 'جرعة' => 'dosage',
        _ => '',
      };
      if (kind.isEmpty || !RegExp(r'[:：]').hasMatch(b.text)) return paragraph;
      final accent = kind == 'warning' ? cs.error
          : kind == 'dosage' ? cs.tertiary : cs.primary;
      return Container(
        key: ValueKey('book_callout_$kind'),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: cs.surfaceContainerLow,
          borderRadius: BorderRadius.circular(12),
          border: BorderDirectional(start: BorderSide(color: accent, width: 4)),
        ),
        child: paragraph,
      );
    }

    Widget buildBlock(int k, BookBlock b) {""")
    text = replace_once(text,
        "BookKind.para => wrap(m.Text.rich(TextSpan(children: _readerSpans(b.text, bodyStyle, cs.primary)), textAlign: align), hit(bookBlockText(b))),",
        "BookKind.para => wrap(clinicalParagraph(b), hit(bookBlockText(b))),")
    return text


def apply_completion(original, changed):
    """Apply the reviewed Flutter diff to the staged restoration files."""
    patch = Path(__file__).with_name("reader_completion.patch").resolve()
    with tempfile.TemporaryDirectory(prefix="medlog-reader-") as directory:
        root = Path(directory)
        for path in COMPLETION:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(changed[path] if path in changed else original.read(path))
        subprocess.run(["git", "apply", "--no-index", str(patch)], cwd=root, check=True)
        for path in COMPLETION:
            changed[path] = (root / path).read_bytes()


def main():
    src, dst = map(Path, sys.argv[1:3])
    if src.resolve() == dst.resolve():
        raise ValueError("Candidate must not overwrite its base")
    if hashlib.sha256(src.read_bytes()).hexdigest() != BASE:
        raise ValueError("Base archive changed; re-review before applying")
    regression = Path(__file__).with_name("section_regression.dart.inc").read_text(encoding="utf-8")
    anchor = "  test('neighbors follow declared chapters and within-chapter source order',"
    with zipfile.ZipFile(src) as original:
        if original.testzip() is not None:
            raise ValueError("Invalid source archive")
        changed = {
            SOURCE: patch_source(original.read(SOURCE).decode("utf-8")).encode("utf-8"),
            TEST: replace_once(original.read(TEST).decode("utf-8"), anchor,
                               regression + anchor).encode("utf-8"),
            BOOK: patch_book_text(original.read(BOOK).decode("utf-8")).encode("utf-8"),
            INTEGRITY: replace_once(original.read(INTEGRITY).decode("utf-8"),
                "    test('repeated meaningful standalone lines survive book parsing', () {",
                Path(__file__).with_name("content_regression.dart.inc").read_text(encoding="utf-8") +
                "    test('repeated meaningful standalone lines survive book parsing', () {").encode("utf-8"),
        }
        apply_completion(original, changed)
        with zipfile.ZipFile(dst, "w") as output:
            output.comment = original.comment
            for item in original.infolist():
                data = changed[item.filename] if item.filename in changed else original.read(item.filename)
                output.writestr(copy(item), data)
        with zipfile.ZipFile(dst) as candidate:
            if candidate.testzip() is not None or candidate.namelist() != original.namelist():
                raise ValueError("Invalid candidate archive")
            actual = {name for name in original.namelist()
                      if original.read(name) != candidate.read(name)}
            if actual != set(changed):
                raise ValueError(f"Unexpected changed entries: {actual}")
    print("Candidate changed exactly:", ", ".join(sorted(changed)))
    print("SHA-256:", hashlib.sha256(dst.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
