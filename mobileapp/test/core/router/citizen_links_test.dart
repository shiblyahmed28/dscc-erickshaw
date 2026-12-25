import 'package:dscc_erickshaw/core/router/citizen_links.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('only pages with a screen stay in the app', () {
    expect(citizenRoute('/home'), '/c/home');
    expect(citizenRoute('/profile'), '/c/profile');
    expect(citizenRoute('/notifications'), '/c/notifications');
    expect(citizenRoute('/applications/a-1'), '/c/applications/a-1');
    expect(citizenRoute('/dues/inv-1/pay'), '/c/bills/inv-1');
    expect(citizenRoute('/cases'), '/c/pay');
    expect(citizenRoute('/apply'), '/c/apply');
    const id = '0f0e0d0c-0b0a-4000-8000-000000000001';
    expect(citizenRoute('/apply/$id'), '/c/apply/$id');
    // every other kind of target the server's next actions use (next_actions.py)
    for (final target in ['/privacy', '/apply/a-1']) {
      expect(citizenRoute(target), isNull, reason: target);
    }
  });

  test('the portal is beside the API, also under a path', () {
    expect(
      portalUrl('http://localhost:8080/api/v1', '/dues/i/pay'),
      'http://localhost:8080/citizen/dues/i/pay',
    );
    expect(
      portalUrl('https://spectrumbd.net/erickshaw/api/v1', '/apply'),
      'https://spectrumbd.net/erickshaw/citizen/apply',
    );
  });

  test('a message link gives the portal page, whatever the server', () {
    expect(
      portalPath('https://spectrumbd.net/erickshaw/citizen/applications/a-1'),
      '/applications/a-1',
    );
    expect(portalPath('http://localhost:8080/citizen/cases'), '/cases');
    for (final other in ['', 'https://x.test/officer/tasks', '%%%']) {
      expect(portalPath(other), isNull, reason: other);
    }
  });
}
