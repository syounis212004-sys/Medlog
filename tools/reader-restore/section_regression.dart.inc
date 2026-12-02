  testWidgets('reader restoration: sections collapse independently',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(600, 1200));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await open(tester);
    final intro = find.text(_intro, findRichText: true);
    final heading = find.text('Clinical sections', findRichText: true);
    final paragraph = find.text(
        'Clinical paragraph number 0. Review these synthetic observations independently.',
        findRichText: true);
    expect(intro.hitTestable(), findsOneWidget,
        reason: 'The first section starts open');
    expect(heading.hitTestable(), findsOneWidget,
        reason: 'The second heading remains visible');
    expect(paragraph.hitTestable(), findsNothing,
        reason: 'READER_RESTORE_COLLAPSE: later sections start closed');
    await tester.tap(heading.hitTestable());
    await tester.pumpAndSettle();
    expect(paragraph.hitTestable(), findsOneWidget,
        reason: 'READER_RESTORE_COLLAPSE: tapping opens the second section');
    expect(intro.hitTestable(), findsOneWidget,
        reason: 'The first section stays open when the second opens');
    await tester.tap(heading.hitTestable());
    await tester.pumpAndSettle();
    expect(paragraph.hitTestable(), findsNothing,
        reason: 'Tapping again closes only the second section');
    expect(tester.takeException(), isNull);
  });


  testWidgets('reader restoration: outline opens collapsed search target',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(600, 1200));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await open(tester);
    await tester.tap(find.byKey(const ValueKey('reader_outline')));
    await tester.pumpAndSettle();
    final search = find.byKey(const ValueKey('reader_outline_search'));
    expect(search, findsOneWidget);
    await tester.enterText(search, 'Clinical sections');
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('reader_outline_result_0')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('reader_outline_result_0')));
    await tester.pumpAndSettle();
    expect(find.text('Clinical paragraph number 0. Review these synthetic observations independently.',
        findRichText: true).hitTestable(), findsOneWidget);
    expect(tester.takeException(), isNull);
  });


  testWidgets('reader restoration: expand and collapse all source sections',
      (tester) async {
    await tester.binding.setSurfaceSize(const Size(600, 1200));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    await open(tester);
    final button = find.byKey(const ValueKey('reader_expand_all'));
    final paragraph = find.text(
        'Clinical paragraph number 0. Review these synthetic observations independently.',
        findRichText: true);
    expect(paragraph.hitTestable(), findsNothing);
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(paragraph.hitTestable(), findsOneWidget);
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(paragraph.hitTestable(), findsNothing);
    expect(tester.takeException(), isNull);
  });

