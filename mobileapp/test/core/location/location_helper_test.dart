import 'package:dscc_erickshaw/core/location/location_helper.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:geolocator/geolocator.dart';

/// A phone whose owner declines Google's "location accuracy".
class _Phone extends GeolocatorPlatform {
  _Phone({this.gps = true});

  final bool gps;
  final asked = <LocationSettings?>[];

  @override
  Future<bool> isLocationServiceEnabled() async => true;

  @override
  Future<LocationPermission> checkPermission() async =>
      LocationPermission.whileInUse;

  @override
  Future<Position> getCurrentPosition({
    LocationSettings? locationSettings,
  }) async {
    asked.add(locationSettings);
    final own =
        locationSettings is AndroidSettings &&
        locationSettings.forceLocationManager;
    if (!own || !gps) throw const LocationServiceDisabledException();
    return Position(
      latitude: 23.71,
      longitude: 90.41,
      timestamp: DateTime(2026),
      accuracy: 5,
      altitude: 0,
      altitudeAccuracy: 0,
      heading: 0,
      headingAccuracy: 0,
      speed: 0,
      speedAccuracy: 0,
    );
  }
}

void main() {
  test("declining Google's accuracy leaves the phone's own GPS", () async {
    final phone = GeolocatorPlatform.instance = _Phone();
    final place = await const LocationHelper().here();
    expect((place.lat, place.lon), (23.71, 90.41));
    expect(phone.asked, hasLength(2));
  });

  test('without any position the owner is told so', () async {
    GeolocatorPlatform.instance = _Phone(gps: false);
    await expectLater(
      const LocationHelper().here(),
      throwsA(
        isA<LocationException>().having(
          (e) => e.problem,
          'problem',
          LocationProblem.notFound,
        ),
      ),
    );
  });
}
