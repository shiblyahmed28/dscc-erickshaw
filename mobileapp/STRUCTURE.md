# Folder structure

```
mobileapp/
├── AGENTS.md  README.md  ABOUT.md  INSTRUCTIONS.md  INDEX_FILE.md
├── ARCHITECTURE.md  STRUCTURE.md  API.md  DATABASE.md  UI_GUIDE.md  TESTING.md
├── DECISIONS.md  TODO.md  STATUS.md  CHANGELOG.md  DEMO.md (M4.1)
├── docs/
│   ├── prompts/        M0.1 … M4.1 prompts, M_README.md
│   └── audits/         audit-M0.md … (written by /m-audit)
├── pubspec.yaml  analysis_options.yaml  l10n.yaml
├── assets/
│   ├── fonts/          NotoSansBengali-Regular/Medium/Bold.ttf
│   └── icon/           icon.png (M4.1)
├── lib/
│   ├── main.dart                 runApp(ProviderScope(child: App()))
│   ├── app.dart                  MaterialApp.router, theme, locale
│   ├── l10n/                     app_bn.arb, app_en.arb (generated code is not edited by hand)
│   ├── core/
│   │   ├── api/                  api_client.dart, api_error.dart
│   │   ├── config/               app_config.dart (server addresses)
│   │   ├── models/               officer.dart, scan_result.dart, profile.dart, offence.dart,
│   │   │                         case_preview.dart, case_item.dart, search_result.dart, dashboard.dart
│   │   ├── router/               app_router.dart
│   │   ├── storage/              prefs.dart (shared_preferences helpers)
│   │   ├── theme/                app_theme.dart, app_colors.dart, app_spacing.dart
│   │   └── widgets/              app_scaffold, primary_button, info_card, status_chip,
│   │                             empty_state, error_state, loading_view, auth_image
│   └── features/
│       ├── auth/                 splash, login, not_officer, auth_controller, auth_repository
│       ├── home/                 home_screen, home_controller, widgets/
│       ├── scan/                 scan_screen, scan_controller, scan_repository, token_parser, recent_scans
│       ├── profile/              profile_screen, profile_controller, profile_repository, widgets/
│       ├── cases/                file_case_screen, file_case_controller, case_success_screen,
│       │                         my_cases_screen, case_detail_screen, cases_repository
│       ├── search/               search_screen, search_controller, search_repository, recent_searches
│       └── settings/             settings_screen, server_settings_screen
├── test/                         same folders as lib/ (core/, features/<f>/)
├── android/  ios/                platform projects (flutter create)

backend/apps/mobile/              (M0.3 onward)
├── apps.py  urls.py  views.py  permissions.py  serializers.py
├── profiles.py  cases.py  search.py  dashboard.py  services.py
└── tests/
```

## Routes

| Route | Screen |
| --- | --- |
| `/splash` | splash |
| `/login` | login |
| `/not-officer` | "for officers" |
| `/home`, `/scan`, `/search`, `/settings` | the four tabs |
| `/settings/server` | server settings |
| `/profile/:type/:id` | profile (`type` = vehicle, person, licence) |
| `/profile/:type/:id/case` | file case |
| `/cases` | my cases |
| `/cases/:id` | case detail |
