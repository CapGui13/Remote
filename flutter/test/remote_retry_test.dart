import 'package:flutter_hbb/models/remote_retry.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('only explicit transient desktop errors are eligible', () {
    for (final text in ['Timeout', 'Reset by the peer', 'Remote desktop is offline']) {
      expect(remoteTransientFailure('error', 'Connection Error', text), isTrue);
    }
    for (final text in ['Wrong password', 'Remote requires a verified peer identity',
      'Peer handshake id mismatch (possible MITM)', 'Permission denied',
      'Connection closed manually', 'Incoming only mode', 'Failed to connect',
      'Authentication failed', 'Timeout: authentication']) {
      expect(remoteTransientFailure('error', 'Connection Error', text), isFalse);
    }
    expect(remoteTransientFailure('input-password', 'Connection Error', 'Timeout'), isFalse);
    expect(remoteTransientFailure('error', 'Privacy mode', 'Timeout'), isFalse);
  });

  test('backoff caps at thirty seconds and budget is finite', () {
    var delay = 1;
    final sequence = <int>[];
    for (var i = 0; i < 9; i++) {
      sequence.add(delay);
      delay = nextRemoteRetryDelay(delay);
    }
    expect(sequence, [1, 2, 4, 8, 16, 30, 30, 30, 30]);
    expect(remoteRetryWithinBudget(const Duration(seconds: 89), 30), isTrue);
    expect(remoteRetryWithinBudget(const Duration(seconds: 91), 30), isFalse);
    expect(remoteRetryWithinBudget(const Duration(minutes: 2), 1), isFalse);
  });

  testWidgets('replacement cancels old timer', (tester) async {
    final timer = SessionRetryTimer();
    final seen = <String>[];
    timer.schedule(const Duration(seconds: 1), () => seen.add('old'));
    timer.schedule(const Duration(seconds: 2), () => seen.add('new'));
    await tester.pump(const Duration(seconds: 1));
    expect(seen, isEmpty);
    await tester.pump(const Duration(seconds: 1));
    expect(seen, ['new']);
    timer.cancel();
  });

  testWidgets('cancellation prevents retries after close or authentication', (tester) async {
    final timer = SessionRetryTimer();
    var calls = 0;
    timer.schedule(const Duration(seconds: 3), () => calls++);
    await tester.pump(const Duration(seconds: 1));
    timer.cancel();
    await tester.pump(const Duration(seconds: 5));
    expect(calls, 0);
  });

  testWidgets('one callback can safely schedule next retry', (tester) async {
    final timer = SessionRetryTimer();
    var calls = 0;
    timer.schedule(const Duration(seconds: 1), () {
      calls++;
      timer.schedule(const Duration(seconds: 2), () => calls++);
    });
    await tester.pump(const Duration(seconds: 1));
    expect(calls, 1);
    await tester.pump(const Duration(seconds: 2));
    expect(calls, 2);
    timer.cancel();
  });
}
