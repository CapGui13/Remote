import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

/// Uses the engine's existing ID-only favorites store. No credentials are
/// accepted here, and saving an ID never opens a connection.
class RemoteFavoriteAction extends StatefulWidget {
  const RemoteFavoriteAction({
    super.key,
    required this.id,
    required this.load,
    required this.save,
    required this.label,
    required this.onResult,
  });

  final ValueListenable<TextEditingValue> id;
  final Future<List<String>> Function() load;
  final Future<void> Function(List<String>) save;
  final String label;
  final void Function(bool success) onResult;

  @override
  State<RemoteFavoriteAction> createState() => _RemoteFavoriteActionState();
}

/// Only regular peer IDs; no IP address, URL, external server or password.
String? remoteFavoriteId(String raw) {
  final id = raw.replaceAll(' ', '');
  if (!RegExp(r'^[A-Za-z0-9_-]{1,64}$').hasMatch(id)) return null;
  return id;
}

List<String> addRemoteFavorite(List<String> existing, String id) {
  if (remoteFavoriteId(id) != id) {
    throw ArgumentError('Invalid Remote peer ID');
  }
  return existing.contains(id) ? [...existing] : [...existing, id];
}

class _RemoteFavoriteActionState extends State<RemoteFavoriteAction> {
  bool _busy = false;

  Future<void> _add(String id) async {
    if (_busy) return;
    setState(() => _busy = true);
    bool ok = false;
    try {
      final current = await widget.load();
      if (!current.contains(id)) {
        await widget.save(addRemoteFavorite(current, id));
      }
      ok = (await widget.load()).contains(id);
    } catch (_) {
      // Report failure rather than claiming the native write succeeded.
    }
    if (!mounted) return;
    setState(() => _busy = false);
    widget.onResult(ok);
  }

  @override
  Widget build(BuildContext context) => ValueListenableBuilder<TextEditingValue>(
        valueListenable: widget.id,
        builder: (context, value, _) {
          final id = remoteFavoriteId(value.text);
          return IconButton(
            tooltip: widget.label,
            onPressed: _busy || id == null ? null : () => _add(id),
            icon: _busy
                ? const SizedBox(
                    width: 18, height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.star_border),
          );
        },
      );
}

/// Explains configuration without enabling unattended access by itself.
class RemoteAccessGuide extends StatelessWidget {
  const RemoteAccessGuide({
    super.key,
    required this.heading,
    required this.description,
    required this.actionLabel,
    this.onOpen,
    this.status,
  });

  final String heading;
  final String description;
  final String actionLabel;
  final VoidCallback? onOpen;
  final String? status;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(9),
        border: Border.all(color: theme.dividerColor),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(heading, style: theme.textTheme.titleSmall),
          const SizedBox(height: 5),
          Text(description, style: theme.textTheme.bodySmall),
          if (status != null) ...[
            const SizedBox(height: 8),
            Text(status!, style: theme.textTheme.bodySmall),
          ],
          if (onOpen != null)
            TextButton(
              onPressed: onOpen,
              child: Text(actionLabel),
            ),
        ],
      ),
    );
  }
}


/// Navigation-only setup steps. No credentials, writes, or readiness claims.
class RemoteSetupStep {
  const RemoteSetupStep({
    required this.title,
    required this.description,
    required this.actionLabel,
    this.onOpen,
  });

  final String title;
  final String description;
  final String actionLabel;
  final VoidCallback? onOpen;
}

/// Shows the actual steps the owner must verify, not a fictional progress meter.
class RemoteSetupOverview extends StatelessWidget {
  const RemoteSetupOverview({
    super.key,
    required this.steps,
    required this.note,
  });

  final List<RemoteSetupStep> steps;
  final String note;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (var index = 0; index < steps.length; index++) ...[
          if (index != 0) const Divider(height: 20),
          Text('${index + 1}. ${steps[index].title}',
              style: theme.textTheme.titleSmall),
          const SizedBox(height: 4),
          Text(steps[index].description, style: theme.textTheme.bodyMedium),
          if (steps[index].onOpen != null)
            TextButton(
              onPressed: steps[index].onOpen,
              child: Text(steps[index].actionLabel),
            ),
        ],
        const Divider(height: 24),
        Text(note, style: theme.textTheme.bodySmall),
      ],
    );
  }
}
