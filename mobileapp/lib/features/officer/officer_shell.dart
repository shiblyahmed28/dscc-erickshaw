import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme/app_colors.dart';
import '../../l10n/app_localizations.dart';

/// The officer's tabs: four in the bar and the gold scan button between them.
class OfficerShell extends StatelessWidget {
  const OfficerShell({super.key, required this.shell});

  static const scanBranch = 2;

  final StatefulNavigationShell shell;

  void _go(int i) =>
      shell.goBranch(i, initialLocation: i == shell.currentIndex);

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    Widget item(int index, IconData icon, String label) => Expanded(
      child: _Item(
        icon: icon,
        label: label,
        selected: shell.currentIndex == index,
        onTap: () => _go(index),
      ),
    );
    return Scaffold(
      body: shell,
      floatingActionButton: SizedBox(
        width: 64,
        height: 64,
        child: FloatingActionButton(
          backgroundColor: AppColors.gold,
          foregroundColor: AppColors.goldInk,
          shape: const CircleBorder(
            side: BorderSide(color: Colors.white, width: 4),
          ),
          tooltip: l.navScan,
          onPressed: () => _go(scanBranch),
          child: const Icon(Icons.qr_code_scanner, size: 30),
        ),
      ),
      floatingActionButtonLocation: FloatingActionButtonLocation.centerDocked,
      bottomNavigationBar: BottomAppBar(
        height: 68,
        padding: EdgeInsets.zero,
        color: AppColors.card,
        child: Row(
          children: [
            item(0, Icons.home_outlined, l.navHome),
            item(1, Icons.search, l.navSearch),
            const SizedBox(width: 80),
            item(3, Icons.gavel, l.navCases),
            item(4, Icons.menu, l.navMore),
          ],
        ),
      ),
    );
  }
}

class _Item extends StatelessWidget {
  const _Item({
    required this.icon,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = selected ? AppColors.green : AppColors.ink2;
    return Semantics(
      selected: selected,
      button: true,
      child: InkWell(
        onTap: onTap,
        child: MediaQuery.withClampedTextScaling(
          maxScaleFactor: 1.2,
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, color: color),
              Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 12,
                  color: color,
                  fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
