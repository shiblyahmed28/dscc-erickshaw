import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';

import '../models/licence_form.dart';

enum LocationProblem {
  /// Location is off on the phone.
  off,

  /// Refused; the system may be asked again.
  denied,

  /// Refused for good: only the phone's settings can change it.
  blocked,

  /// No position in time (indoors, no signal).
  notFound,
}

class LocationException implements Exception {
  const LocationException(this.problem);

  final LocationProblem problem;
}

/// Asks the phone once where it is. The position is used for the form only: it
/// is not followed, stored or logged.
class LocationHelper {
  const LocationHelper();

  static const _wait = Duration(seconds: 20);

  Future<PlacePoint> here() async {
    if (!await Geolocator.isLocationServiceEnabled()) {
      throw const LocationException(LocationProblem.off);
    }
    var allowed = await Geolocator.checkPermission();
    if (allowed == LocationPermission.denied) {
      allowed = await Geolocator.requestPermission();
    }
    switch (allowed) {
      case LocationPermission.deniedForever:
        throw const LocationException(LocationProblem.blocked);
      case LocationPermission.denied:
      case LocationPermission.unableToDetermine:
        throw const LocationException(LocationProblem.denied);
      case LocationPermission.whileInUse:
      case LocationPermission.always:
    }
    try {
      final found = await _position();
      return PlacePoint(found.latitude, found.longitude);
    } on Exception {
      throw const LocationException(LocationProblem.notFound);
    }
  }

  static Future<Position> _position() async {
    try {
      return await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(timeLimit: _wait),
      );
    } on LocationServiceDisabledException {
      // Google's "location accuracy" was offered and declined: that is the
      // owner's right, and the phone's own GPS does without it.
      return Geolocator.getCurrentPosition(
        locationSettings: AndroidSettings(
          forceLocationManager: true,
          timeLimit: _wait,
        ),
      );
    }
  }

  Future<bool> openSettings(LocationProblem problem) =>
      problem == LocationProblem.off
      ? Geolocator.openLocationSettings()
      : Geolocator.openAppSettings();
}

final locationHelperProvider = Provider<LocationHelper>(
  (ref) => const LocationHelper(),
);
