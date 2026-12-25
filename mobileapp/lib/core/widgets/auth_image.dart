import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../api/signed_in_client.dart';
import '../theme/app_colors.dart';
import '../theme/spacing.dart';

/// The bytes of a file the signed-in user may see; kept only while shown.
final fileBytesProvider = FutureProvider.autoDispose.family<List<int>, String>(
  (ref, path) => ref.watch(apiClientProvider).bytes(path),
);

/// A photo that needs the sign-in token, so `Image.network` cannot load it.
class AuthImage extends ConsumerWidget {
  const AuthImage({
    super.key,
    required this.path,
    this.size = 96,
    this.fit = BoxFit.cover,
  });

  final String path;
  final double size;
  final BoxFit fit;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final bytes = ref.watch(fileBytesProvider(path));
    const placeholder = ColoredBox(
      color: AppColors.greySoft,
      child: Icon(Icons.image_outlined, color: AppColors.grey),
    );
    return ClipRRect(
      borderRadius: BorderRadius.circular(Radii.button),
      child: SizedBox(
        width: size,
        height: size,
        child: bytes.when(
          data: (data) => Image.memory(
            Uint8List.fromList(data),
            fit: fit,
            errorBuilder: (_, _, _) => placeholder,
          ),
          loading: () => placeholder,
          error: (_, _) => placeholder,
        ),
      ),
    );
  }
}
