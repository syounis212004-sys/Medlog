    testWidgets('explicit clinical callouts preserve complete original text', (tester) async {
      const warning = 'Warning: Do not exceed 0.5 mg/kg.';
      const definition = 'Definition: A descriptive statement.';
      const dosage = 'Dosage: The source states 5 mg.';
      await tester.pumpWidget(MaterialApp(home: Scaffold(
        body: SingleChildScrollView(child: BookBody(
          '$warning\n\n$definition\n\n$dosage', scale: 1)),
      )));
      expect(find.byKey(const ValueKey('book_callout_warning')), findsOneWidget);
      expect(find.byKey(const ValueKey('book_callout_definition')), findsOneWidget);
      expect(find.byKey(const ValueKey('book_callout_dosage')), findsOneWidget);
      for (final source in [warning, definition, dosage]) {
        expect(find.text(source, findRichText: true), findsOneWidget);
      }
      expect(tester.takeException(), isNull);
    });

