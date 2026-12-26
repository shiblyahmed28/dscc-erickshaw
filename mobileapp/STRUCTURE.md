# Folder structure

```
mobileapp/
├── *.md                      documents (INDEX_FILE.md lists them)
├── docs/prompts/             M0.1 … M7.1, M_README.md
├── docs/audits/              audit-M0.md …
├── tool/build_apk.sh         release APKs (`make mobile-apk-*`); live_check.sh (M6.1)
├── dist/                     built APKs (git-ignored)
├── pubspec.yaml  analysis_options.yaml  l10n.yaml
├── assets/fonts/  assets/icon/
├── lib/
│   ├── main.dart  app.dart
│   ├── l10n/                 app_bn.arb, app_en.arb
│   ├── core/
│   │   ├── auth/             Keycloak gateway, token store, session
│   │   ├── api/              api_client.dart, api_error.dart
│   │   ├── config/           app_config.dart
│   │   ├── models/           me, scan_result, profile, offence, case_preview, officer (day, case,
│   │   │                     search and task of M2.2), next_action, application, tracker, timeline, slot,
│   │   │                     invoice, payment, fine, vehicle, licence, notification, citizen_profile
│   │   ├── router/           app_router.dart
│   │   ├── theme/            app_colors.dart, app_theme.dart, spacing.dart
│   │   ├── widgets/          app_scaffold, buttons, status_chip, todo_card, step_tracker, progress_dashes,
│   │   │                     info_card, alert_banner, empty_state, error_state, load_error, loading_view, auth_image,
│   │   │                     wizard_scaffold, field_error, document_picker
│   │   ├── nfc/              tag_reader.dart, ndef_uri.dart
│   │   ├── files/            pdf_download.dart
│   │   ├── location/         location_helper.dart
│   │   └── util/             bn_digits.dart, open_url.dart, random_key.dart
│   └── features/
│       ├── auth/             splash, wrong_role, auth_controller, auth_repository
│       ├── role/             role_screen
│       ├── settings/         settings_screen, server_settings_screen, language_card
│       ├── citizen/
│       │   ├── signup/  home/  notifications/  profile/
│       │   ├── applications/ (list, detail, answer, booking)
│       │   ├── payments/     (dues, paid, fines, pay)
│       │   ├── apply/        (chooser, erickshaw, driving, garage)
│       │   ├── mine/         (vehicles, licences, qr)
│       │   └── services/     (in-app browser list)
│       └── officer/
│           ├── home/  scan/  profile/  tags/  cases/  search/  more/ (tasks, settings)
├── test/                     same tree as lib/
└── android/                  flavors local and live

backend/apps/mobile/          officer endpoints (M0.3 onward)
```

## Routes

| Route | Screen |
| --- | --- |
| `/splash`, `/role`, `/signup`, `/wrong-role` | start (the role screen opens the sign-in page itself) |
| `/c/home`, `/c/apps`, `/c/pay`, `/c/mine`, `/c/profile` | citizen tabs |
| `/c/applications/:id`, `/c/apply` (the chooser), `/c/apply/new`, `/c/apply/:id`, `/c/apply/:id/done`, `/c/licences/driving`, `/c/licences/garage`, `/c/licence-forms/:id`, `/c/bills/:id`, `/c/notifications` | citizen pages; the other services are a list on the tab `/c/mine` |
| `/o/home`, `/o/search`, `/o/scan`, `/o/cases`, `/o/more` | officer tabs |
| `/o/profile/:type/:id`, `/o/profile/:type/:id/case`, `/o/profile/:type/:id/case/done`, `/o/profile/vehicle/:id/tags`, `/o/cases/:id`, `/o/tasks` | officer pages |
| `/settings`, `/settings/server` | settings |
