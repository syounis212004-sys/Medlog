"""Stage hybrid-reader recovery on the verified 5.11.0 source only."""
import argparse
import hashlib
from pathlib import Path

BASE_SHA = "e5770f3710c73ccd3b3295b1b2c290bd69786874fc66854533f4077cacd315dc"

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("Source anchor changed: " + old[:120])
    return text.replace(old, new, 1)

def add_test(root):
    p = root / "test/article_reader_navigation_test.dart"
    t = p.read_text(encoding="utf-8")
    anchor = "  test('neighbors follow declared chapters and within-chapter source order',"
    test = """  testWidgets('source heading is a reversible section card and search reopens it',
      (tester) async {
    await open(tester);
    await tester.tap(find.byKey(const ValueKey('article_find')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('find_field')), 'Clinical sections');
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('find_close')));
    await tester.pumpAndSettle();
    final heading = find.text('Clinical sections', findRichText: true).hitTestable();
    final card = find.ancestor(of: heading, matching: find.byWidgetPredicate(
      (w) => w.key is ValueKey<String> &&
          (w.key as ValueKey<String>).value.startsWith('reader_section_toggle_'),
    ));
    expect(card, findsOneWidget, reason: 'HYBRID_RED_SECTION_CARD');
    const paragraph = 'Clinical paragraph number 0. Review these synthetic observations independently.';
    final body = find.text(paragraph, findRichText: true);
    expect(body.hitTestable(), findsOneWidget);
    await tester.tap(heading);
    await tester.pumpAndSettle();
    expect(body, findsNothing);
    await tester.tap(heading);
    await tester.pumpAndSettle();
    expect(body.hitTestable(), findsOneWidget);
    await tester.tap(heading);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('article_find')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('find_field')), 'last unique target');
    await tester.pumpAndSettle();
    expect(find.text(_last, findRichText: true).hitTestable(), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

"""
    p.write_text(replace_once(t, anchor, test + anchor), encoding="utf-8")

def apply(root):
    p = root / "lib/screens_article.dart"
    t = p.read_text(encoding="utf-8")
    t = replace_once(t, "  final Set<int> _open = {};", """  final Set<int> _open = {};
  final Set<String> _sourceOpen = {};
  bool get _allSourceOpen => _source.where((row) => row.sectionStart)
      .every((row) => _sourceOpen.contains(row.section));""")
    t = replace_once(t, "    _source = rows;", """    _source = rows;
    _sourceOpen.clear();
    if (rows.isNotEmpty) _sourceOpen.add(rows.first.section);""")
    t = replace_once(t, "    map[_posKey] = {'id': row?.id, 'section': row?.section};",
        """    map[_posKey] = {
      'id': row?.id, 'section': row?.section,
      'openSections': _sourceOpen.toList(),
    };""")
    t = replace_once(t, "    final id = position['id'];", """    if (position['openSections'] case final List savedOpen) {
      final valid = _source.where((row) => row.sectionStart).map((row) => row.section).toSet();
      _sourceOpen
        ..clear()
        ..addAll(savedOpen.whereType<String>().where(valid.contains));
    }
    final id = position['id'];""")
    t = replace_once(t, "if (target != null) _jumpSource(target.id, animate: false, alignment: 0);",
        "if (target != null) _jumpSource(target.id, animate: false, alignment: 0, reveal: !target.sectionStart);")
    t = replace_once(t, """  void _jumpSource(String id, {bool animate = true, double alignment = 0.04}) =>
      _jumpWhenBuilt(() => _sourceRows[id], animate: animate, alignment: alignment);""",
        """  void _jumpSource(String id, {bool animate = true, double alignment = 0.04, bool reveal = true}) {
    final target = _source.where((row) => row.id == id).firstOrNull;
    if (reveal && target != null && !_sourceOpen.contains(target.section)) {
      setState(() => _sourceOpen.add(target.section));
    }
    _jumpWhenBuilt(() => _sourceRows[id], animate: animate, alignment: alignment);
  }""")
    t = replace_once(t, "for (final row in _source) if (row.table == null || store.libShowTables) row,",
        """for (final row in _source)
         if ((row.sectionStart || _sourceOpen.contains(row.section)) &&
             (row.table == null || store.libShowTables)) row,""")
    # The existing source heading is replaced by the existing card component.
    # Keep the separate indexed rows for long sections; do not build all prose in a card.
    anchor = "    if (row.table case final LibTable table) {"
    t = replace_once(t, anchor, """    if (row.sectionStart) {
      final images = _imagesAt(row);
      return Directionality(
        key: ValueKey(row.id),
        textDirection: textDirection,
        child: _SecCard(
          key: ValueKey('reader_section_toggle_${row.section}'),
          title: row.heading!,
          icon: canonIcon(canonOf(row.heading!)),
          accent: active ? color.tertiary : null,
          open: _sourceOpen.contains(row.section),
          onToggle: () {
            setState(() {
              if (!_sourceOpen.remove(row.section)) _sourceOpen.add(row.section);
            });
            _onScroll();
          },
          child: images.isEmpty ? const SizedBox.shrink() :
              _ImgStrip(images: images, all: _imgList, height: 150),
        ),
      );
    }
""" + anchor)
    t = replace_once(t, "       if (_showSource) const SizedBox.shrink(key: _sourceMarker),".lstrip(),
        """if (_showSource && _source.isNotEmpty)
         Align(
           alignment: AlignmentDirectional.centerEnd,
           child: TextButton.icon(
             onPressed: () {
               setState(() {
                 if (_allSourceOpen) {
                   _sourceOpen.clear();
                 } else {
                   _sourceOpen.addAll(_source.where((row) => row.sectionStart).map((row) => row.section));
                 }
               });
               _onScroll();
             },
             icon: const Icon(Ph.caretUpDown),
             label: Text(tr(_allSourceOpen ? 'Collapse all' : 'Expand all')),
           ),
         ),
       if (_showSource) const SizedBox.shrink(key: _sourceMarker),""".replace("\n       ", "\n      "))
    p.write_text(t, encoding="utf-8")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["test", "apply"])
    p.add_argument("root", type=Path)
    p.add_argument("archive", type=Path)
    args = p.parse_args()
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != BASE_SHA:
        raise SystemExit("Unexpected source archive; re-review before patching")
    (add_test if args.mode == "test" else apply)(args.root)
