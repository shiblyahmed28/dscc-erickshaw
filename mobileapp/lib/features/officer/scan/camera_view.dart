import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/spacing.dart';
import '../../../l10n/app_localizations.dart';

/// The camera: built only while the scan page is on screen, so leaving the
/// page releases it. Tests put a plain box in its place.
typedef CameraBuilder = Widget Function(ValueChanged<String> onCode);

final cameraBuilderProvider = Provider<CameraBuilder>(
  (ref) =>
      (onCode) => CameraView(onCode: onCode),
);

class CameraView extends StatefulWidget {
  const CameraView({super.key, required this.onCode});

  final ValueChanged<String> onCode;

  @override
  State<CameraView> createState() => _CameraViewState();
}

class _CameraViewState extends State<CameraView> with WidgetsBindingObserver {
  final _controller = MobileScannerController(formats: [BarcodeFormat.qrCode]);

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // without the permission yet, the request itself pauses the app
    if (!_controller.value.hasCameraPermission) return;
    if (state == AppLifecycleState.resumed) {
      unawaited(_controller.start());
    } else if (state == AppLifecycleState.inactive) {
      unawaited(_controller.stop());
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    unawaited(_controller.dispose());
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return MobileScanner(
      controller: _controller,
      onDetect: (capture) {
        final text = capture.barcodes.firstOrNull?.rawValue;
        if (text != null) widget.onCode(text);
      },
      errorBuilder: (_, error) => CameraProblem(
        denied: error.errorCode == MobileScannerErrorCode.permissionDenied,
        onRetry: () => unawaited(_controller.start()),
      ),
      // drawn only while there is a picture
      overlayBuilder: (_, _) => Stack(
        fit: StackFit.expand,
        children: [
          const IgnorePointer(child: _Frame()),
          Positioned(
            top: Space.s,
            right: Space.s,
            child: IconButton.filledTonal(
              tooltip: l.torch,
              onPressed: () => unawaited(_controller.toggleTorch()),
              icon: const Icon(Icons.flashlight_on_outlined),
            ),
          ),
        ],
      ),
    );
  }
}

/// The gold square to aim with.
class _Frame extends StatelessWidget {
  const _Frame();

  @override
  Widget build(BuildContext context) => Center(
    child: FractionallySizedBox(
      widthFactor: 0.7,
      child: AspectRatio(
        aspectRatio: 1,
        child: DecoratedBox(
          decoration: BoxDecoration(
            border: Border.all(color: AppColors.gold, width: 4),
            borderRadius: BorderRadius.circular(Radii.card),
          ),
        ),
      ),
    ),
  );
}

/// Why there is no picture, and what to do.
class CameraProblem extends StatelessWidget {
  const CameraProblem({
    super.key,
    required this.denied,
    required this.onRetry,
    this.openSettings = Geolocator.openAppSettings,
  });

  final bool denied;
  final VoidCallback onRetry;

  /// Opens this app's page in the phone's settings.
  final Future<bool> Function() openSettings;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return ColoredBox(
      color: AppColors.ink,
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(Space.l),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(
                Icons.no_photography_outlined,
                color: Colors.white,
                size: 48,
              ),
              const SizedBox(height: Space.m),
              Text(
                denied ? l.cameraDenied : l.cameraError,
                textAlign: TextAlign.center,
                style: const TextStyle(color: Colors.white),
              ),
              const SizedBox(height: Space.m),
              if (denied)
                FilledButton(
                  onPressed: openSettings,
                  child: Text(l.openAppSettings),
                ),
              TextButton(
                style: TextButton.styleFrom(foregroundColor: Colors.white),
                onPressed: onRetry,
                child: Text(l.retry),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
