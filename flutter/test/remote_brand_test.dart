import 'package:flutter/material.dart';
import 'package:flutter_hbb/desktop/widgets/remote_brand.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  for (final brightness in Brightness.values) {
    testWidgets('Remote preview preserves attribution in ${brightness.name}',
        (tester) async {
      await tester.pumpWidget(MaterialApp(
        theme: ThemeData(brightness: brightness),
        home: const Scaffold(
          body: SizedBox(
            width: 200,
            child: RemoteBrand(attribution: 'Utilise la technologie RustDesk'),
          ),
        ),
      ));
      expect(find.text('Remote'), findsOneWidget);
      expect(find.text('PREVIEW / APERÇU'), findsOneWidget);
      expect(find.text('Utilise la technologie RustDesk'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }
}
