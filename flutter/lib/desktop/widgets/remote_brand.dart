import 'package:flutter/material.dart';

/// Visible preview identity only. Native service and protocol identities are
/// intentionally left unchanged until installation isolation is validated.
class RemoteBrand extends StatelessWidget {
  const RemoteBrand({super.key, required this.attribution});
  final String attribution;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 16, 12, 4),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.desktop_windows_outlined,
              size: 32, color: theme.colorScheme.primary),
          const SizedBox(height: 4),
          Text('Remote',
              style: theme.textTheme.headlineSmall
                  ?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 3),
          Text('PREVIEW / APERÇU',
              textAlign: TextAlign.center, style: theme.textTheme.labelSmall),
          const SizedBox(height: 4),
          Text(attribution,
              textAlign: TextAlign.center, style: theme.textTheme.bodySmall),
        ],
      ),
    );
  }
}
