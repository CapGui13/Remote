import 'package:flutter/material.dart';
import 'package:flutter_hbb/desktop/widgets/remote_quick_actions.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('favorite ID is normalized without accepting network targets', () {
    expect(remoteFavoriteId('123 456 789'), '123456789');
    expect(remoteFavoriteId('my-PC_2'), 'my-PC_2');
    for (final id in ['', ' ', '1.2.3.4', 'peer@server', 'https://x',
      '123:21116', 'a/b', 'a\\b', 'a\n2', List.filled(65, 'a').join()]) {
      expect(remoteFavoriteId(id), isNull, reason: id);
    }
  });

  test('adding a favorite keeps existing IDs and is idempotent', () {
    final original = ['123', '456'];
    expect(addRemoteFavorite(original, '789'), ['123', '456', '789']);
    expect(addRemoteFavorite(original, '123'), original);
    expect(original, ['123', '456']);
    expect(() => addRemoteFavorite(original, 'a@b'), throwsArgumentError);
  });

  testWidgets('empty input disabled; explicit click saves ID once',
      (tester) async {
    final controller = TextEditingController();
    final favorites = <String>['456'];
    var writes = 0;
    final results = <bool>[];
    await tester.pumpWidget(MaterialApp(home: Scaffold(body:
        RemoteFavoriteAction(
          id: controller, label: 'Favorite',
          load: () async => [...favorites],
          save: (ids) async { writes++; favorites..clear()..addAll(ids); },
          onResult: results.add,
        ))));
    expect(tester.widget<IconButton>(find.byType(IconButton)).onPressed, isNull);
    controller.text = '123 456';
    await tester.pump();
    await tester.tap(find.byType(IconButton));
    await tester.pumpAndSettle();
    expect(favorites, ['456', '123456']);
    expect(results, [true]);
    await tester.tap(find.byType(IconButton));
    await tester.pumpAndSettle();
    expect(writes, 1);
    expect(results, [true, true]);
    await tester.pumpWidget(const SizedBox());
    controller.dispose();
  });

  testWidgets('failed native save is reported', (tester) async {
    final controller = TextEditingController(text: '123');
    final results = <bool>[];
    await tester.pumpWidget(MaterialApp(home: Scaffold(body:
        RemoteFavoriteAction(
          id: controller, label: 'Favorite',
          load: () async => [],
          save: (_) async => throw StateError('write failed'),
          onResult: results.add,
        ))));
    await tester.tap(find.byType(IconButton));
    await tester.pumpAndSettle();
    expect(results, [false]);
    await tester.pumpWidget(const SizedBox());
    controller.dispose();
  });

  testWidgets('setup overview never opens settings without explicit action',
      (tester) async {
    final opened = <String>[];
    await tester.pumpWidget(MaterialApp(home: Scaffold(body:
        SingleChildScrollView(child: RemoteSetupOverview(
          steps: [
            RemoteSetupStep(title: 'Security', description: 'Owner approval',
                actionLabel: 'Open security', onOpen: () => opened.add('security')),
            const RemoteSetupStep(title: 'Unavailable network',
                description: 'Not enabled', actionLabel: 'Open network'),
            RemoteSetupStep(title: 'Remove access', description: 'Revoke permissions',
                actionLabel: 'Review access', onOpen: () => opened.add('revoke')),
          ],
          note: 'Preview, not ready',
        )))));
    expect(opened, isEmpty);
    expect(find.text('1. Security'), findsOneWidget);
    expect(find.text('2. Unavailable network'), findsOneWidget);
    expect(find.text('Open network'), findsNothing);
    expect(find.text('Preview, not ready'), findsOneWidget);
    await tester.tap(find.text('Open security'));
    expect(opened, ['security']);
    expect(find.text('3. Remove access'), findsOneWidget);
    await tester.ensureVisible(find.text('Review access'));
    await tester.tap(find.text('Review access'));
    expect(opened, ['security', 'revoke']);
    expect(tester.takeException(), isNull);
  });

  for (final brightness in Brightness.values) {
    testWidgets('access guide works at 180px in ${brightness.name}', (tester) async {
      var opened = 0;
      await tester.pumpWidget(MaterialApp(
        theme: ThemeData(brightness: brightness),
        home: Scaffold(body: SizedBox(width: 180, child: RemoteAccessGuide(
          heading: 'Permanent access',
          description: 'Install the service and set a unique password in Security.',
          actionLabel: 'Configure',
          status: 'Internet enrollment not enabled',
          onOpen: () => opened++,
        )))));
      expect(find.text('Internet enrollment not enabled'), findsOneWidget);
      expect(opened, 0);
      await tester.tap(find.text('Configure'));
      expect(opened, 1);
      expect(tester.takeException(), isNull);
    });
  }
}
