import 'package:material_ui/material_ui.dart';

import '../theme/spacing.dart';

/// A page: app bar, scrolling body and an optional big button at the bottom.
class AppScaffold extends StatelessWidget {
  const AppScaffold({
    super.key,
    required this.title,
    required this.children,
    this.actions,
    this.bottom,
    this.headerColor,
  });

  final String title;
  final List<Widget> children;
  final List<Widget>? actions;
  final Widget? bottom;
  final Color? headerColor;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(title),
      actions: actions,
      backgroundColor: headerColor,
    ),
    body: SafeArea(
      child: ListView.separated(
        padding: const EdgeInsets.all(Space.m),
        itemCount: children.length,
        separatorBuilder: (_, _) => const SizedBox(height: Space.m),
        itemBuilder: (_, i) => children[i],
      ),
    ),
    bottomNavigationBar: bottom == null
        ? null
        : SafeArea(
            child: Padding(
              padding: const EdgeInsets.all(Space.m),
              child: bottom,
            ),
          ),
  );
}
