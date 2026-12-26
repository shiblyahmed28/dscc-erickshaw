import 'package:material_ui/material_ui.dart';

/// Keeps a text field apart for a screen reader. A field that stands alone in
/// its card otherwise takes the headings around it as its own name.
class FieldNode extends StatelessWidget {
  const FieldNode({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Semantics(container: true, child: child);
}
