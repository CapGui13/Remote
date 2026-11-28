import 'dart:async';

/// Retry only transient network failures of an already authenticated desktop
/// session. Never infer that a password, policy or identity failure is transient.
bool remoteTransientFailure(String type, String title, String text) =>
    type == 'error' &&
    title == 'Connection Error' &&
    const {'Timeout', 'Reset by the peer', 'Remote desktop is offline'}
        .contains(text);

const remoteRetryBudget = Duration(minutes: 2);
const remoteRetryMaxDelay = 30;

int nextRemoteRetryDelay(int previous) =>
    previous >= remoteRetryMaxDelay ~/ 2 ? remoteRetryMaxDelay : previous * 2;

bool remoteRetryWithinBudget(Duration elapsed, int delaySeconds) =>
    delaySeconds > 0 &&
    elapsed + Duration(seconds: delaySeconds) <= remoteRetryBudget;

/// A single pending callback. Canceling also prevents stale callbacks from
/// executing after a new error, manual retry, success or session close.
class SessionRetryTimer {
  Timer? _timer;
  int _generation = 0;

  void cancel() {
    _generation++;
    _timer?.cancel();
    _timer = null;
  }

  void schedule(Duration delay, void Function() callback) {
    cancel();
    final generation = _generation;
    _timer = Timer(delay, () {
      if (_generation != generation) return;
      _timer = null;
      callback();
    });
  }
}
