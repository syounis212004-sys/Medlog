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
