import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medlog/book_text.dart';
import 'package:medlog/book_tidy.dart';
import 'package:medlog/library.dart';
import 'package:medlog/lib_text.dart' show sentences;

void main() {
  group('structured reader: original text integrity', () {
    test('repeated meaningful standalone lines survive book parsing', () {
      const warning = 'Do not administer this medicine.';
      final source = List.filled(4, warning).join('\n\n');
      final blocks = parseBookText(source);
      expect(blocks.map((b) => b.text).join('\n').split(warning).length - 1,
          4, reason: 'READER_RED_REPEAT_PARSE');
    });

    test('standalone numerical medical values are not page furniture', () {
      final blocks = parseBookText('120\n\n0\n\n95');
      expect(blocks.map((b) => b.text).join('\n'), '120\n0\n95',
          reason: 'READER_RED_NUMERIC_VALUES');
    });

    test('ambiguous line-end clinical compound keeps its hyphen', () {
      final blocks = parseBookText('Treatment with a beta-\nblocker may be considered.');
      expect(blocks.map((b) => b.text).join(' '),
          'Treatment with a beta-blocker may be considered.',
          reason: 'READER_RED_CLINICAL_HYPHEN');
    });

    test('long original paragraph is not artificially fragmented', () {
      final paragraph = List.filled(12,
          'Review the clinical context before choosing a treatment.').join(' ');
      expect(splitLongParagraph(paragraph), [paragraph],
          reason: 'READER_RED_PARAGRAPH_FRAGMENTATION');
    });

    test('medical abbreviations are not sentence boundaries', () {
      const source = 'The route is i.v. (intravenous) in the source. This is a second sentence.';
      expect(sentences(source), [
        'The route is i.v. (intravenous) in the source.',
        'This is a second sentence.',
      ], reason: 'READER_RED_MEDICAL_ABBREVIATIONS');
    });

    testWidgets('book reader shows every original block without extra tap', (tester) async {
      final source = List.generate(14, (i) => 'Clinical observation number $i.').join('\n\n');
      await tester.pumpWidget(MaterialApp(
        home: Scaffold(body: SingleChildScrollView(child: BookBody(source, scale: 1))),
      ));
      expect(find.text('Clinical observation number 13.', findRichText: true),
          findsOneWidget, reason: 'READER_RED_HIDDEN_BLOCKS');
      expect(find.byKey(const ValueKey('book_more')), findsNothing);
    });


    test('explicit headings preserve four source levels and body order', () {
      final blocks = parseBookText(
        '# Overview\nClinical context without punctuation\n## Assessment\n'
        '### Tests\n#### Interpretation\nReview the results.');
      expect(blocks.map((b) => b.kind).toList(), [
        BookKind.heading, BookKind.para, BookKind.heading,
        BookKind.heading, BookKind.heading, BookKind.para,
      ], reason: 'READER_RED_HEADING_LEVELS');
      expect(blocks.where((b) => b.kind == BookKind.heading).map((b) => b.level),
          [1, 2, 3, 4], reason: 'READER_RED_HEADING_LEVELS');
      expect(blocks.map((b) => b.text), [
        'Overview', 'Clinical context without punctuation', 'Assessment',
        'Tests', 'Interpretation', 'Review the results.',
      ], reason: 'READER_RED_HEADING_LEVELS');
    });

    test('explicit heading is not absorbed by a list or margin note', () {
      final blocks = parseBookText(
        '• Review the context\n## Assessment\n'
        'KEY FACT Check the result\n### Follow-up\nReview again.');
      expect(blocks.map((b) => b.kind), [
        BookKind.bullet, BookKind.heading, BookKind.keyFact,
        BookKind.heading, BookKind.para,
      ], reason: 'READER_RED_HEADING_BOUNDARY');
      expect(blocks[1].text, 'Assessment');
      expect(blocks[3].text, 'Follow-up');
    });

    testWidgets('Arabic headings retain direction and visual hierarchy',
        (tester) async {
      await tester.pumpWidget(MaterialApp(home: Scaffold(
        body: SingleChildScrollView(child: BookBody(
          '# التشخيص\n## التقييم\n### الفحوصات\n#### المتابعة\n'
          'تجب مراجعة الحالة السريرية كاملة.', scale: 1.5)),
      )));
      final first = find.text('التشخيص');
      final fourth = find.text('المتابعة');
      expect(first, findsOneWidget, reason: 'READER_RED_HEADING_RTL');
      expect(fourth, findsOneWidget, reason: 'READER_RED_HEADING_RTL');
      expect(Directionality.of(tester.element(first)), TextDirection.rtl);
      expect(tester.widget<Text>(first).style!.fontSize!,
          greaterThan(tester.widget<Text>(fourth).style!.fontSize!),
          reason: 'READER_RED_HEADING_RTL');
      expect(tester.takeException(), isNull);
    });


    testWidgets('mixed-language blocks use their own reading direction',
        (tester) async {
      const english = 'This section contains clinical information in English.';
      const arabic = 'يجب مراجعة التشخيص.';
      await tester.pumpWidget(MaterialApp(home: Scaffold(
        body: SingleChildScrollView(child: BookBody(
          '$english\n\n$arabic\n\n$english', scale: 1)),
      )));
      final en = find.text(english, findRichText: true);
      final ar = find.text(arabic, findRichText: true);
      expect(en, findsNWidgets(2));
      expect(ar, findsOneWidget);
      expect(Directionality.of(tester.element(en.first)), TextDirection.ltr);
      expect(Directionality.of(tester.element(ar)), TextDirection.rtl,
          reason: 'READER_RED_MIXED_DIRECTION');
      expect(tester.takeException(), isNull);
    });

    testWidgets('search highlights a match in the key fact continuation',
        (tester) async {
      final theme = ThemeData();
      await tester.pumpWidget(MaterialApp(theme: theme, home: Scaffold(
        body: BookBody('KEY FACT Review:\nUnique marker',
            scale: 1, focus: 'marker'),
      )));
      final line = find.text('Unique marker');
      expect(line, findsOneWidget);
      final flash = find.ancestor(of: line, matching: find.byWidgetPredicate(
        (w) => w is Container && w.decoration is BoxDecoration &&
          (w.decoration as BoxDecoration).color ==
            theme.colorScheme.tertiary.withAlpha(60),
      ));
      expect(flash, findsOneWidget, reason: 'READER_RED_NOTE_SEARCH');
    });

    testWidgets('complete prose retains full theme text contrast',
        (tester) async {
      const paragraph = 'Review the clinical context. Consider the other findings.';
      final theme = ThemeData.dark();
      await tester.pumpWidget(MaterialApp(theme: theme, home: Scaffold(
        body: BookBody(paragraph, scale: 1),
      )));
      final widget = tester.widget<Text>(find.byWidgetPredicate(
        (w) => w is Text && w.textSpan?.toPlainText() == paragraph,
      ));
      final span = widget.textSpan! as TextSpan;
      final spans = span.children!.whereType<TextSpan>();
      expect(spans, isNotEmpty);
      expect(spans.every((s) => s.style?.color == theme.colorScheme.onSurface),
          isTrue, reason: 'READER_RED_FULL_CONTRAST');
    });

    testWidgets('reading text stays centered and readable at wide and narrow widths',
        (tester) async {
      addTearDown(() => tester.binding.setSurfaceSize(null));
      const paragraph = 'Clinical context must remain available at every reading width.';
      await tester.binding.setSurfaceSize(const Size(1200, 800));
      await tester.pumpWidget(MaterialApp(home: Scaffold(
        body: SizedBox.expand(child: SingleChildScrollView(
          child: BookBody(paragraph, scale: 1),
        )),
      )));
      final prose = find.text(paragraph, findRichText: true);
      expect(prose, findsOneWidget);
      final wide = tester.getRect(prose);
      expect(wide.width, lessThanOrEqualTo(740.0),
          reason: 'READER_RED_MAX_WIDTH');
      expect(wide.center.dx, closeTo(600, 1));
      await tester.binding.setSurfaceSize(const Size(360, 800));
      await tester.pumpWidget(MaterialApp(theme: ThemeData.dark(), home: Scaffold(
        body: SizedBox.expand(child: SingleChildScrollView(
          child: BookBody(paragraph, scale: 1.8),
        )),
      )));
      expect(tester.getSize(prose).width, lessThanOrEqualTo(360.0));
      expect(tester.getRect(prose).center.dx, closeTo(180, 1));
      expect(tester.takeException(), isNull);
    });

    test('identical warnings in different margin notes survive', () {
      const warning = 'Do not administer this medicine if contraindicated.';
      final source = <LibSection>[
        LibSection(kMarginHeading, warning, []),
        LibSection('Another condition', 'A different clinical context.', []),
        LibSection(kMarginHeading, warning, []),
      ];
      final result = tidyBookSections(source);
      expect(result.map((s) => s.text).join('\n').split(warning).length - 1,
          2, reason: 'READER_RED_REPEAT_TIDY');
    });

    test('same section titles in different contexts keep order and content', () {
      const warning = 'Review the current medication before prescribing.';
      final source = <LibSection>[
        LibSection('Management', warning, []),
        LibSection('Different condition', 'A separate clinical context.', []),
        LibSection('Management', warning, []),
      ];
      final result = tidyBookSections(source);
      expect(result.map((s) => s.heading).toList(),
          source.map((s) => s.heading).toList(),
          reason: 'READER_RED_SECTION_ORDER');
    });
  });
}
