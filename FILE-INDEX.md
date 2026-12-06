heisenberg@Lenovo:~/projects/dscc/dscc-erickshaw$ tree -L 4
.
├── ABOUT.md
├── admin_credentials.md
├── AGENTS.md
├── backend
│   ├── apps
│   │   ├── citizen
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── payment_views.py
│   │   │   ├── permissions.py
│   │   │   ├── __pycache__
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── throttles.py
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── compliance
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── cycles.py
│   │   │   ├── documents.py
│   │   │   ├── dues.py
│   │   │   ├── eligibility.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── hooks.py
│   │   │   ├── __init__.py
│   │   │   ├── jobs.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── permissions.py
│   │   │   ├── public_urls.py
│   │   │   ├── public_views.py
│   │   │   ├── __pycache__
│   │   │   ├── renewals.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── serials.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── core
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── audit.py
│   │   │   ├── bangla_calendar.py
│   │   │   ├── calendar.py
│   │   │   ├── calendar_services.py
│   │   │   ├── city.py
│   │   │   ├── colour.py
│   │   │   ├── config_views.py
│   │   │   ├── converters.py
│   │   │   ├── enums.py
│   │   │   ├── events.py
│   │   │   ├── exceptions.py
│   │   │   ├── files.py
│   │   │   ├── filters.py
│   │   │   ├── fixtures
│   │   │   ├── health.py
│   │   │   ├── i18n.py
│   │   │   ├── __init__.py
│   │   │   ├── language.py
│   │   │   ├── links.py
│   │   │   ├── logging.py
│   │   │   ├── management
│   │   │   ├── messages.py
│   │   │   ├── middleware.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── modules.py
│   │   │   ├── numbering.py
│   │   │   ├── pagination.py
│   │   │   ├── pdf.py
│   │   │   ├── permissions.py
│   │   │   ├── pii.py
│   │   │   ├── __pycache__
│   │   │   ├── rule_schemas.py
│   │   │   ├── rule_services.py
│   │   │   ├── rules.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── settings_registry.py
│   │   │   ├── settings_services.py
│   │   │   ├── settings_store.py
│   │   │   ├── settings_views.py
│   │   │   ├── storage.py
│   │   │   ├── tasks.py
│   │   │   ├── testing
│   │   │   ├── tests
│   │   │   ├── timeline.py
│   │   │   ├── urls.py
│   │   │   ├── versioning.py
│   │   │   └── views.py
│   │   ├── driving
│   │   │   ├── application_form.py
│   │   │   ├── apps.py
│   │   │   ├── enums.py
│   │   │   ├── exam.py
│   │   │   ├── exam_serializers.py
│   │   │   ├── exam_views.py
│   │   │   ├── gates.py
│   │   │   ├── __init__.py
│   │   │   ├── issue.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── notifications.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── enforcement
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── blocks.py
│   │   │   ├── citizen_views.py
│   │   │   ├── enums.py
│   │   │   ├── filing.py
│   │   │   ├── history.py
│   │   │   ├── idempotency.py
│   │   │   ├── __init__.py
│   │   │   ├── jobs.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── offences.py
│   │   │   ├── payers.py
│   │   │   ├── __pycache__
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── finance
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── channels.py
│   │   │   ├── counter_day.py
│   │   │   ├── documents.py
│   │   │   ├── enums.py
│   │   │   ├── fees.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── invoices.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── mushak.py
│   │   │   ├── ops_views.py
│   │   │   ├── payees.py
│   │   │   ├── payment_serializers.py
│   │   │   ├── payments.py
│   │   │   ├── payment_views.py
│   │   │   ├── permissions.py
│   │   │   ├── public_urls.py
│   │   │   ├── __pycache__
│   │   │   ├── receipts.py
│   │   │   ├── reconciliation.py
│   │   │   ├── refunds.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tax.py
│   │   │   ├── tax_services.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   ├── views.py
│   │   │   └── words.py
│   │   ├── fleet
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── bluebook_events.py
│   │   │   ├── bluebook_labels.py
│   │   │   ├── bluebook.py
│   │   │   ├── bluebook_records.py
│   │   │   ├── bluebook_view.py
│   │   │   ├── card_settings.py
│   │   │   ├── card_settings_views.py
│   │   │   ├── chassis_approval.py
│   │   │   ├── chassis_import.py
│   │   │   ├── chassis_selectors.py
│   │   │   ├── chassis_serializers.py
│   │   │   ├── chassis_services.py
│   │   │   ├── chassis_views.py
│   │   │   ├── documents.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── management
│   │   │   ├── manufacturers.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── number_format_views.py
│   │   │   ├── numbering_format.py
│   │   │   ├── permissions.py
│   │   │   ├── plate_settings.py
│   │   │   ├── plate_settings_views.py
│   │   │   ├── portal_views.py
│   │   │   ├── profile_serializers.py
│   │   │   ├── profiles.py
│   │   │   ├── profile_urls.py
│   │   │   ├── profile_views.py
│   │   │   ├── protection.py
│   │   │   ├── __pycache__
│   │   │   ├── qr.py
│   │   │   ├── qr_services.py
│   │   │   ├── qr_urls.py
│   │   │   ├── qr_views.py
│   │   │   ├── quota.py
│   │   │   ├── registration_services.py
│   │   │   ├── review_views.py
│   │   │   ├── sales.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── submissions.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── timeline.py
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── garage
│   │   │   ├── application_form.py
│   │   │   ├── apps.py
│   │   │   ├── enums.py
│   │   │   ├── expiry.py
│   │   │   ├── __init__.py
│   │   │   ├── issue.py
│   │   │   ├── kinds.py
│   │   │   ├── notifications.py
│   │   │   ├── renewal.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── site_visit.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── geo
│   │   │   ├── access.py
│   │   │   ├── address.py
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── area_services.py
│   │   │   ├── area_text.py
│   │   │   ├── area_views.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── fixtures
│   │   │   ├── geography.py
│   │   │   ├── geometry.py
│   │   │   ├── __init__.py
│   │   │   ├── licensing_adoption.py
│   │   │   ├── licensing_view.py
│   │   │   ├── management
│   │   │   ├── map_labels.py
│   │   │   ├── mapquery.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── permissions.py
│   │   │   ├── place_services.py
│   │   │   ├── place_views.py
│   │   │   ├── preview.py
│   │   │   ├── public_urls.py
│   │   │   ├── __pycache__
│   │   │   ├── sample.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── tracing.py
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── iam
│   │   │   ├── access.py
│   │   │   ├── act_as_views.py
│   │   │   ├── admin.py
│   │   │   ├── admin_views.py
│   │   │   ├── apps.py
│   │   │   ├── authentication.py
│   │   │   ├── contact.py
│   │   │   ├── disposable_domains.txt
│   │   │   ├── docgen.py
│   │   │   ├── enums.py
│   │   │   ├── exceptions.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── keycloak_admin.py
│   │   │   ├── keycloak_jwks.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── otp.py
│   │   │   ├── permissions.py
│   │   │   ├── profile_serializers.py
│   │   │   ├── profile_views.py
│   │   │   ├── public_urls.py
│   │   │   ├── __pycache__
│   │   │   ├── registry.py
│   │   │   ├── scoping.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services
│   │   │   ├── signatory.py
│   │   │   ├── super_admin.py
│   │   │   ├── tasks.py
│   │   │   ├── testing.py
│   │   │   ├── tests
│   │   │   ├── throttles.py
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── __init__.py
│   │   ├── licensing
│   │   │   ├── admin.py
│   │   │   ├── adoption.py
│   │   │   ├── application_issue.py
│   │   │   ├── appointment_serializers.py
│   │   │   ├── appointments.py
│   │   │   ├── appointment_views.py
│   │   │   ├── apps.py
│   │   │   ├── checklist_documents.py
│   │   │   ├── checklists.py
│   │   │   ├── checklist_views.py
│   │   │   ├── committee_documents.py
│   │   │   ├── committees.py
│   │   │   ├── committee_views.py
│   │   │   ├── documents.py
│   │   │   ├── enums.py
│   │   │   ├── gates.py
│   │   │   ├── __init__.py
│   │   │   ├── jobs.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── numbers.py
│   │   │   ├── pdf_service.py
│   │   │   ├── __pycache__
│   │   │   ├── scoring.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── manufacturing
│   │   │   ├── admin.py
│   │   │   ├── application_form.py
│   │   │   ├── apps.py
│   │   │   ├── company_apps.py
│   │   │   ├── __init__.py
│   │   │   ├── issue.py
│   │   │   ├── migrations
│   │   │   ├── model_form.py
│   │   │   ├── model_issue.py
│   │   │   ├── models.py
│   │   │   ├── portal_views.py
│   │   │   ├── __pycache__
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── notify
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── audiences.py
│   │   │   ├── catalogue.py
│   │   │   ├── defaults.py
│   │   │   ├── enums.py
│   │   │   ├── event_names.py
│   │   │   ├── filters.py
│   │   │   ├── guard.py
│   │   │   ├── __init__.py
│   │   │   ├── labels.py
│   │   │   ├── management
│   │   │   ├── matrix.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── permissions.py
│   │   │   ├── __pycache__
│   │   │   ├── registration.py
│   │   │   ├── rendering.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── sms.py
│   │   │   ├── sms_texts.py
│   │   │   ├── subscribers.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── ops
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── permissions.py
│   │   │   ├── __pycache__
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── person
│   │   │   ├── addresses.py
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── checks.py
│   │   │   ├── counters.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── licences.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── nid_limits.py
│   │   │   ├── permissions.py
│   │   │   ├── __pycache__
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── timeline.py
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── police
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── dashboard.py
│   │   │   ├── enums.py
│   │   │   ├── __init__.py
│   │   │   ├── jobs.py
│   │   │   ├── management
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── __pycache__
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   ├── __pycache__
│   │   │   └── __init__.cpython-314.pyc
│   │   ├── reports
│   │   │   ├── admin.py
│   │   │   ├── apps.py
│   │   │   ├── cache.py
│   │   │   ├── catalogue.py
│   │   │   ├── dashboard.py
│   │   │   ├── datasets.py
│   │   │   ├── definitions.py
│   │   │   ├── enums.py
│   │   │   ├── filters.py
│   │   │   ├── __init__.py
│   │   │   ├── labels.py
│   │   │   ├── management
│   │   │   ├── map.py
│   │   │   ├── migrations
│   │   │   ├── models.py
│   │   │   ├── modules.py
│   │   │   ├── module_views.py
│   │   │   ├── permissions.py
│   │   │   ├── __pycache__
│   │   │   ├── report_modules.py
│   │   │   ├── revenue.py
│   │   │   ├── scope.py
│   │   │   ├── selectors.py
│   │   │   ├── serializers.py
│   │   │   ├── services.py
│   │   │   ├── subscribers.py
│   │   │   ├── tasks.py
│   │   │   ├── tests
│   │   │   ├── urls.py
│   │   │   └── views.py
│   │   └── workflow
│   │       ├── admin.py
│   │       ├── appeal_serializers.py
│   │       ├── appeals.py
│   │       ├── appeal_views.py
│   │       ├── approval_policies.py
│   │       ├── approval_selectors.py
│   │       ├── approval_serializers.py
│   │       ├── approvals.py
│   │       ├── approval_views.py
│   │       ├── apps.py
│   │       ├── billing.py
│   │       ├── blocks.py
│   │       ├── card_print.py
│   │       ├── chassis_review.py
│   │       ├── checks.py
│   │       ├── clock.py
│   │       ├── effects.py
│   │       ├── engine.py
│   │       ├── enums.py
│   │       ├── filters.py
│   │       ├── fitness.py
│   │       ├── form1.py
│   │       ├── forms.py
│   │       ├── garage_change.py
│   │       ├── gates.py
│   │       ├── handover.py
│   │       ├── __init__.py
│   │       ├── inspection_context.py
│   │       ├── issuance.py
│   │       ├── letters.py
│   │       ├── licence_apps.py
│   │       ├── licence_views.py
│   │       ├── limits.py
│   │       ├── management
│   │       ├── migrations
│   │       ├── models.py
│   │       ├── open_requests.py
│   │       ├── permissions.py
│   │       ├── plate_print.py
│   │       ├── __pycache__
│   │       ├── regfee.py
│   │       ├── registration_serializers.py
│   │       ├── registration_urls.py
│   │       ├── registration_views.py
│   │       ├── rejection.py
│   │       ├── renewals.py
│   │       ├── requests.py
│   │       ├── required_documents.py
│   │       ├── reversals.py
│   │       ├── search.py
│   │       ├── search_views.py
│   │       ├── selectors.py
│   │       ├── serializers.py
│   │       ├── service_requests.py
│   │       ├── services.py
│   │       ├── service_view.py
│   │       ├── simulation.py
│   │       ├── sla.py
│   │       ├── steps.py
│   │       ├── tasks.py
│   │       ├── tests
│   │       ├── throttles.py
│   │       ├── timeline.py
│   │       ├── tracker.py
│   │       ├── transitions.py
│   │       ├── upload_quality.py
│   │       ├── urls.py
│   │       ├── views.py
│   │       └── zones.py
│   ├── be_full.log
│   ├── ci.log
│   ├── config
│   │   ├── api_router.py
│   │   ├── asgi.py
│   │   ├── celery.py
│   │   ├── __init__.py
│   │   ├── __pycache__
│   │   │   ├── api_router.cpython-314.pyc
│   │   │   ├── celery.cpython-314.pyc
│   │   │   ├── __init__.cpython-314.pyc
│   │   │   └── urls.cpython-314.pyc
│   │   ├── settings
│   │   │   ├── base.py
│   │   │   ├── dev.py
│   │   │   ├── _email.py
│   │   │   ├── __init__.py
│   │   │   ├── prod.py
│   │   │   ├── __pycache__
│   │   │   └── test.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── conftest.py
│   ├── coverage.xml
│   ├── docker
│   │   └── entrypoint.sh
│   ├── Dockerfile
│   ├── fe.log
│   ├── final.log
│   ├── htmlcov
│   │   ├── class_index.html
│   │   ├── coverage_html_cb_54cfdca1.js
│   │   ├── favicon_32_cb_c827f16f.png
│   │   ├── function_index.html
│   │   ├── index.html
│   │   ├── keybd_closed_cb_900cfef5.png
│   │   ├── status.json
│   │   ├── style_cb_4667309f.css
│   │   ├── z_00db916ae609269e_citizen_accounts_py.html
│   │   ├── z_00db916ae609269e__common_py.html
│   │   ├── z_00db916ae609269e___init___py.html
│   │   ├── z_00db916ae609269e_offices_py.html
│   │   ├── z_00db916ae609269e_organisations_py.html
│   │   ├── z_00db916ae609269e_profiles_py.html
│   │   ├── z_00db916ae609269e_roles_py.html
│   │   ├── z_00db916ae609269e_users_py.html
│   │   ├── z_1196000f3dec20fe_purge_demo_data_py.html
│   │   ├── z_132699ac1778f870_adoption_py.html
│   │   ├── z_132699ac1778f870_application_issue_py.html
│   │   ├── z_132699ac1778f870_appointments_py.html
│   │   ├── z_132699ac1778f870_appointment_views_py.html
│   │   ├── z_132699ac1778f870_checklist_documents_py.html
│   │   ├── z_132699ac1778f870_checklists_py.html
│   │   ├── z_132699ac1778f870_checklist_views_py.html
│   │   ├── z_132699ac1778f870_committee_documents_py.html
│   │   ├── z_132699ac1778f870_committees_py.html
│   │   ├── z_132699ac1778f870_committee_views_py.html
│   │   ├── z_132699ac1778f870_documents_py.html
│   │   ├── z_132699ac1778f870_gates_py.html
│   │   ├── z_132699ac1778f870_jobs_py.html
│   │   ├── z_132699ac1778f870_models_py.html
│   │   ├── z_132699ac1778f870_numbers_py.html
│   │   ├── z_132699ac1778f870_pdf_service_py.html
│   │   ├── z_132699ac1778f870_scoring_py.html
│   │   ├── z_132699ac1778f870_selectors_py.html
│   │   ├── z_132699ac1778f870_serializers_py.html
│   │   ├── z_132699ac1778f870_services_py.html
│   │   ├── z_132699ac1778f870_tasks_py.html
│   │   ├── z_132699ac1778f870_views_py.html
│   │   ├── z_178caf31a8fa8d46_bootstrap_admin_py.html
│   │   ├── z_178caf31a8fa8d46_check_duplicate_phones_py.html
│   │   ├── z_178caf31a8fa8d46_gen_docs_py.html
│   │   ├── z_178caf31a8fa8d46_mark_citizen_logins_py.html
│   │   ├── z_178caf31a8fa8d46_seed_admins_py.html
│   │   ├── z_178caf31a8fa8d46_seed_dev_users_py.html
│   │   ├── z_178caf31a8fa8d46_seed_sample_signatures_py.html
│   │   ├── z_178caf31a8fa8d46_seed_super_admin_py.html
│   │   ├── z_1e10e35e35bc8f64_admin_views_py.html
│   │   ├── z_1e10e35e35bc8f64_authentication_py.html
│   │   ├── z_1e10e35e35bc8f64_contact_py.html
│   │   ├── z_1e10e35e35bc8f64_docgen_py.html
│   │   ├── z_1e10e35e35bc8f64_keycloak_admin_py.html
│   │   ├── z_1e10e35e35bc8f64_keycloak_jwks_py.html
│   │   ├── z_1e10e35e35bc8f64_models_py.html
│   │   ├── z_1e10e35e35bc8f64_otp_py.html
│   │   ├── z_1e10e35e35bc8f64_profile_views_py.html
│   │   ├── z_1e10e35e35bc8f64_registry_py.html
│   │   ├── z_1e10e35e35bc8f64_scoping_py.html
│   │   ├── z_1e10e35e35bc8f64_selectors_py.html
│   │   ├── z_1e10e35e35bc8f64_serializers_py.html
│   │   ├── z_1e10e35e35bc8f64_services_py.html
│   │   ├── z_1e10e35e35bc8f64_signatory_py.html
│   │   ├── z_1e10e35e35bc8f64_super_admin_py.html
│   │   ├── z_1e10e35e35bc8f64_tasks_py.html
│   │   ├── z_1e10e35e35bc8f64_throttles_py.html
│   │   ├── z_327835ee41264a3a_simulate_days_py.html
│   │   ├── z_383a9f6282ed4e5e_application_form_py.html
│   │   ├── z_383a9f6282ed4e5e_company_apps_py.html
│   │   ├── z_383a9f6282ed4e5e_issue_py.html
│   │   ├── z_383a9f6282ed4e5e_model_form_py.html
│   │   ├── z_383a9f6282ed4e5e_model_issue_py.html
│   │   ├── z_383a9f6282ed4e5e_models_py.html
│   │   ├── z_383a9f6282ed4e5e_portal_views_py.html
│   │   ├── z_383a9f6282ed4e5e_services_py.html
│   │   ├── z_383a9f6282ed4e5e_tasks_py.html
│   │   ├── z_383a9f6282ed4e5e_views_py.html
│   │   ├── z_3ebdde52642ec49e_appeals_py.html
│   │   ├── z_3ebdde52642ec49e_appeal_views_py.html
│   │   ├── z_3ebdde52642ec49e_approval_policies_py.html
│   │   ├── z_3ebdde52642ec49e_approval_selectors_py.html
│   │   ├── z_3ebdde52642ec49e_approvals_py.html
│   │   ├── z_3ebdde52642ec49e_approval_views_py.html
│   │   ├── z_3ebdde52642ec49e_billing_py.html
│   │   ├── z_3ebdde52642ec49e_card_print_py.html
│   │   ├── z_3ebdde52642ec49e_checks_py.html
│   │   ├── z_3ebdde52642ec49e_effects_py.html
│   │   ├── z_3ebdde52642ec49e_engine_py.html
│   │   ├── z_3ebdde52642ec49e_fitness_py.html
│   │   ├── z_3ebdde52642ec49e_form1_py.html
│   │   ├── z_3ebdde52642ec49e_forms_py.html
│   │   ├── z_3ebdde52642ec49e_garage_change_py.html
│   │   ├── z_3ebdde52642ec49e_gates_py.html
│   │   ├── z_3ebdde52642ec49e_handover_py.html
│   │   ├── z_3ebdde52642ec49e_inspection_context_py.html
│   │   ├── z_3ebdde52642ec49e_issuance_py.html
│   │   ├── z_3ebdde52642ec49e_licence_apps_py.html
│   │   ├── z_3ebdde52642ec49e_licence_views_py.html
│   │   ├── z_3ebdde52642ec49e_limits_py.html
│   │   ├── z_3ebdde52642ec49e_models_py.html
│   │   ├── z_3ebdde52642ec49e_open_requests_py.html
│   │   ├── z_3ebdde52642ec49e_plate_print_py.html
│   │   ├── z_3ebdde52642ec49e_regfee_py.html
│   │   ├── z_3ebdde52642ec49e_registration_views_py.html
│   │   ├── z_3ebdde52642ec49e_rejection_py.html
│   │   ├── z_3ebdde52642ec49e_renewals_py.html
│   │   ├── z_3ebdde52642ec49e_requests_py.html
│   │   ├── z_3ebdde52642ec49e_reversals_py.html
│   │   ├── z_3ebdde52642ec49e_selectors_py.html
│   │   ├── z_3ebdde52642ec49e_serializers_py.html
│   │   ├── z_3ebdde52642ec49e_service_requests_py.html
│   │   ├── z_3ebdde52642ec49e_services_py.html
│   │   ├── z_3ebdde52642ec49e_service_view_py.html
│   │   ├── z_3ebdde52642ec49e_simulation_py.html
│   │   ├── z_3ebdde52642ec49e_steps_py.html
│   │   ├── z_3ebdde52642ec49e_tasks_py.html
│   │   ├── z_3ebdde52642ec49e_throttles_py.html
│   │   ├── z_3ebdde52642ec49e_timeline_py.html
│   │   ├── z_3ebdde52642ec49e_tracker_py.html
│   │   ├── z_3ebdde52642ec49e_transitions_py.html
│   │   ├── z_3ebdde52642ec49e_upload_quality_py.html
│   │   ├── z_3ebdde52642ec49e_views_py.html
│   │   ├── z_4a138757538c5cda_payment_views_py.html
│   │   ├── z_4a138757538c5cda_selectors_py.html
│   │   ├── z_4a138757538c5cda_services_py.html
│   │   ├── z_4a138757538c5cda_throttles_py.html
│   │   ├── z_4a138757538c5cda_views_py.html
│   │   ├── z_5804675bea77167c_jobs_py.html
│   │   ├── z_5804675bea77167c_selectors_py.html
│   │   ├── z_5804675bea77167c_serializers_py.html
│   │   ├── z_5804675bea77167c_services_py.html
│   │   ├── z_5804675bea77167c_tasks_py.html
│   │   ├── z_5804675bea77167c_views_py.html
│   │   ├── z_598daff08e598232_dashboard_py.html
│   │   ├── z_598daff08e598232_datasets_py.html
│   │   ├── z_598daff08e598232_filters_py.html
│   │   ├── z_598daff08e598232_models_py.html
│   │   ├── z_598daff08e598232_modules_py.html
│   │   ├── z_598daff08e598232_revenue_py.html
│   │   ├── z_598daff08e598232_scope_py.html
│   │   ├── z_598daff08e598232_selectors_py.html
│   │   ├── z_598daff08e598232_serializers_py.html
│   │   ├── z_598daff08e598232_services_py.html
│   │   ├── z_598daff08e598232_tasks_py.html
│   │   ├── z_598daff08e598232_views_py.html
│   │   ├── z_5c262a675bf0e41e_models_py.html
│   │   ├── z_67dcc207215cebb1_addresses_py.html
│   │   ├── z_67dcc207215cebb1_checks_py.html
│   │   ├── z_67dcc207215cebb1_licences_py.html
│   │   ├── z_67dcc207215cebb1_models_py.html
│   │   ├── z_67dcc207215cebb1_nid_limits_py.html
│   │   ├── z_67dcc207215cebb1_selectors_py.html
│   │   ├── z_67dcc207215cebb1_serializers_py.html
│   │   ├── z_67dcc207215cebb1_services_py.html
│   │   ├── z_67dcc207215cebb1_tasks_py.html
│   │   ├── z_67dcc207215cebb1_timeline_py.html
│   │   ├── z_67dcc207215cebb1_views_py.html
│   │   ├── z_7a24ece678bee5e8_address_py.html
│   │   ├── z_7a24ece678bee5e8_area_services_py.html
│   │   ├── z_7a24ece678bee5e8_area_views_py.html
│   │   ├── z_7a24ece678bee5e8_geometry_py.html
│   │   ├── z_7a24ece678bee5e8_map_labels_py.html
│   │   ├── z_7a24ece678bee5e8_mapquery_py.html
│   │   ├── z_7a24ece678bee5e8_models_py.html
│   │   ├── z_7a24ece678bee5e8_place_services_py.html
│   │   ├── z_7a24ece678bee5e8_place_views_py.html
│   │   ├── z_7a24ece678bee5e8_preview_py.html
│   │   ├── z_7a24ece678bee5e8_selectors_py.html
│   │   ├── z_7a24ece678bee5e8_services_py.html
│   │   ├── z_7a24ece678bee5e8_tracing_py.html
│   │   ├── z_7a24ece678bee5e8_views_py.html
│   │   ├── z_80dd2bb5aabac3e1_hub_sync_py.html
│   │   ├── z_8acd8e9af32e3260_make_chassis_sample_py.html
│   │   ├── z_8acd8e9af32e3260_make_manufacturer_sample_py.html
│   │   ├── z_93c768f2a145a812_filing_py.html
│   │   ├── z_93c768f2a145a812_idempotency_py.html
│   │   ├── z_93c768f2a145a812_jobs_py.html
│   │   ├── z_93c768f2a145a812_models_py.html
│   │   ├── z_93c768f2a145a812_offences_py.html
│   │   ├── z_93c768f2a145a812_permissions_py.html
│   │   ├── z_93c768f2a145a812_selectors_py.html
│   │   ├── z_93c768f2a145a812_serializers_py.html
│   │   ├── z_93c768f2a145a812_services_py.html
│   │   ├── z_93c768f2a145a812_tasks_py.html
│   │   ├── z_93c768f2a145a812_views_py.html
│   │   ├── z_a1b1ccf524a19aff_models_py.html
│   │   ├── z_a90dbd9b8811ea13_seed_templates_py.html
│   │   ├── z_aabdfed729b7a717_resume_stalled_payments_py.html
│   │   ├── z_aabdfed729b7a717_seed_policies_py.html
│   │   ├── z_aabdfed729b7a717_simulate_application_py.html
│   │   ├── z_b14ce49806a99a28_extract_areas_from_map_py.html
│   │   ├── z_b14ce49806a99a28_import_admin_zones_py.html
│   │   ├── z_b14ce49806a99a28_import_areas_py.html
│   │   ├── z_b14ce49806a99a28_import_ward_boundaries_py.html
│   │   ├── z_b14ce49806a99a28_import_wards_py.html
│   │   ├── z_b14ce49806a99a28_seed_geo_py.html
│   │   ├── z_cbf14644c8d5045e_kpi_benchmark_py.html
│   │   ├── z_cbf14644c8d5045e_map_benchmark_py.html
│   │   ├── z_cccc9e8a3f5541c3_counter_day_py.html
│   │   ├── z_cccc9e8a3f5541c3_invoices_py.html
│   │   ├── z_cccc9e8a3f5541c3_models_py.html
│   │   ├── z_cccc9e8a3f5541c3_mushak_py.html
│   │   ├── z_cccc9e8a3f5541c3_ops_views_py.html
│   │   ├── z_cccc9e8a3f5541c3_payees_py.html
│   │   ├── z_cccc9e8a3f5541c3_payments_py.html
│   │   ├── z_cccc9e8a3f5541c3_payment_views_py.html
│   │   ├── z_cccc9e8a3f5541c3_receipts_py.html
│   │   ├── z_cccc9e8a3f5541c3_reconciliation_py.html
│   │   ├── z_cccc9e8a3f5541c3_refunds_py.html
│   │   ├── z_cccc9e8a3f5541c3_services_py.html
│   │   ├── z_cccc9e8a3f5541c3_tasks_py.html
│   │   ├── z_cccc9e8a3f5541c3_tax_py.html
│   │   ├── z_cccc9e8a3f5541c3_tax_services_py.html
│   │   ├── z_cccc9e8a3f5541c3_views_py.html
│   │   ├── z_d194324a23a165ff_bluebook_events_py.html
│   │   ├── z_d194324a23a165ff_bluebook_py.html
│   │   ├── z_d194324a23a165ff_bluebook_records_py.html
│   │   ├── z_d194324a23a165ff_bluebook_view_py.html
│   │   ├── z_d194324a23a165ff_card_settings_py.html
│   │   ├── z_d194324a23a165ff_chassis_approval_py.html
│   │   ├── z_d194324a23a165ff_chassis_import_py.html
│   │   ├── z_d194324a23a165ff_chassis_selectors_py.html
│   │   ├── z_d194324a23a165ff_chassis_services_py.html
│   │   ├── z_d194324a23a165ff_chassis_views_py.html
│   │   ├── z_d194324a23a165ff_documents_py.html
│   │   ├── z_d194324a23a165ff_manufacturers_py.html
│   │   ├── z_d194324a23a165ff_models_py.html
│   │   ├── z_d194324a23a165ff_numbering_format_py.html
│   │   ├── z_d194324a23a165ff_plate_settings_py.html
│   │   ├── z_d194324a23a165ff_portal_views_py.html
│   │   ├── z_d194324a23a165ff_profiles_py.html
│   │   ├── z_d194324a23a165ff_profile_views_py.html
│   │   ├── z_d194324a23a165ff_protection_py.html
│   │   ├── z_d194324a23a165ff_qr_services_py.html
│   │   ├── z_d194324a23a165ff_quota_py.html
│   │   ├── z_d194324a23a165ff_registration_services_py.html
│   │   ├── z_d194324a23a165ff_review_views_py.html
│   │   ├── z_d194324a23a165ff_sales_py.html
│   │   ├── z_d194324a23a165ff_selectors_py.html
│   │   ├── z_d194324a23a165ff_services_py.html
│   │   ├── z_d194324a23a165ff_submissions_py.html
│   │   ├── z_d194324a23a165ff_tasks_py.html
│   │   ├── z_d194324a23a165ff_views_py.html
│   │   ├── z_d345dcbc156233c4_mock_statement_py.html
│   │   ├── z_d345dcbc156233c4_test_pay_invoice_py.html
│   │   ├── z_d887360476492f6e_cycles_py.html
│   │   ├── z_d887360476492f6e_documents_py.html
│   │   ├── z_d887360476492f6e_dues_py.html
│   │   ├── z_d887360476492f6e_jobs_py.html
│   │   ├── z_d887360476492f6e_models_py.html
│   │   ├── z_d887360476492f6e_renewals_py.html
│   │   ├── z_d887360476492f6e_selectors_py.html
│   │   ├── z_d887360476492f6e_serializers_py.html
│   │   ├── z_d887360476492f6e_services_py.html
│   │   ├── z_d887360476492f6e_tasks_py.html
│   │   ├── z_d887360476492f6e_views_py.html
│   │   ├── z_e0cf04bcbf8b3cf9_simulate_committee_py.html
│   │   ├── z_ea985c657f321d48_audiences_py.html
│   │   ├── z_ea985c657f321d48_catalogue_py.html
│   │   ├── z_ea985c657f321d48_matrix_py.html
│   │   ├── z_ea985c657f321d48_models_py.html
│   │   ├── z_ea985c657f321d48_rendering_py.html
│   │   ├── z_ea985c657f321d48_serializers_py.html
│   │   ├── z_ea985c657f321d48_services_py.html
│   │   ├── z_ea985c657f321d48_subscribers_py.html
│   │   ├── z_ea985c657f321d48_tasks_py.html
│   │   ├── z_ea985c657f321d48_views_py.html
│   │   ├── z_f23e86575cf2f261_audit_py.html
│   │   ├── z_f23e86575cf2f261_calendar_services_py.html
│   │   ├── z_f23e86575cf2f261_converters_py.html
│   │   ├── z_f23e86575cf2f261_events_py.html
│   │   ├── z_f23e86575cf2f261_exceptions_py.html
│   │   ├── z_f23e86575cf2f261_files_py.html
│   │   ├── z_f23e86575cf2f261_health_py.html
│   │   ├── z_f23e86575cf2f261_logging_py.html
│   │   ├── z_f23e86575cf2f261_models_py.html
│   │   ├── z_f23e86575cf2f261_pii_py.html
│   │   ├── z_f23e86575cf2f261_rule_schemas_py.html
│   │   ├── z_f23e86575cf2f261_rule_services_py.html
│   │   ├── z_f23e86575cf2f261_settings_registry_py.html
│   │   ├── z_f23e86575cf2f261_settings_services_py.html
│   │   ├── z_f23e86575cf2f261_settings_store_py.html
│   │   ├── z_f23e86575cf2f261_storage_py.html
│   │   └── z_f23e86575cf2f261_timeline_py.html
│   ├── integrations
│   │   ├── __init__.py
│   │   ├── intercc
│   │   │   ├── base.py
│   │   │   ├── http.py
│   │   │   ├── __init__.py
│   │   │   ├── mock.py
│   │   │   └── __pycache__
│   │   ├── nid
│   │   │   ├── base.py
│   │   │   ├── __init__.py
│   │   │   ├── mock.py
│   │   │   └── __pycache__
│   │   ├── payments
│   │   │   ├── base.py
│   │   │   ├── bkash.py
│   │   │   ├── __init__.py
│   │   │   ├── manual.py
│   │   │   ├── mock.py
│   │   │   ├── nagad.py
│   │   │   ├── __pycache__
│   │   │   ├── _real.py
│   │   │   ├── rocket.py
│   │   │   ├── scrub.py
│   │   │   └── sslcommerz.py
│   │   ├── __pycache__
│   │   │   └── __init__.cpython-314.pyc
│   │   └── sms
│   │       ├── base.py
│   │       ├── __init__.py
│   │       ├── mock.py
│   │       ├── providers.py
│   │       ├── __pycache__
│   │       └── text.py
│   ├── leak1.log
│   ├── leak2.log
│   ├── leak3.log
│   ├── manage.py
│   ├── mut1.log
│   ├── mut2.log
│   ├── p4a.log
│   ├── pre_iam.log
│   ├── __pycache__
│   │   └── conftest.cpython-314-pytest-9.2.0.pyc
│   ├── pyproject.toml
│   ├── repro1.log
│   ├── requirements
│   │   ├── base.txt
│   │   ├── dev.txt
│   │   └── prod.txt
│   ├── static
│   │   ├── fonts
│   │   │   ├── NOTO-LICENCE.txt
│   │   │   ├── NotoSansBengali-Bold.ttf
│   │   │   ├── NotoSansBengali-Regular.ttf
│   │   │   └── NotoSans-Bold-Latin.ttf
│   │   └── images
│   │       ├── dscc-logo.png
│   │       └── erickshaw-icon.svg
│   ├── templates
│   │   ├── email
│   │   │   └── base.html
│   │   └── pdf
│   │       ├── appeal_letter.html
│   │       ├── blue_book.html
│   │       ├── card.html
│   │       ├── chassis_sale_invoice.html
│   │       ├── checklist.html
│   │       ├── committee_minutes.html
│   │       ├── defect_notice.html
│   │       ├── driver_card.html
│   │       ├── driver_licence.html
│   │       ├── fitness_certificate.html
│   │       ├── form1.html
│   │       ├── invoice.html
│   │       ├── licence.html
│   │       ├── mushak63.html
│   │       ├── _pdf_base.css
│   │       ├── plate_form3.html
│   │       ├── plate.html
│   │       ├── receipt.html
│   │       ├── rejection_letter.html
│   │       └── report_export.html
│   ├── v1.log
│   ├── verify.log
│   ├── x81all.log
│   ├── x81.log
│   ├── x81v2.log
│   ├── x81v.log
│   ├── x82a.log
│   ├── x82c.log
│   ├── x82d.log
│   ├── x82e.log
│   ├── x82f.log
│   ├── x82g.log
│   ├── x82h.log
│   ├── x82i.log
│   ├── x82j.log
│   ├── x82k.log
│   ├── x82l.log
│   ├── x82m.log
│   ├── x82n.log
│   ├── x82o.log
│   ├── x82p.log
│   ├── x82q.log
│   ├── x82r2.log
│   ├── x82r.log
│   ├── x82s.log
│   ├── x82t.log
│   ├── x82u.log
│   ├── x82v.log
│   ├── x82w2.log
│   ├── x82w.log
│   ├── x82x.log
│   ├── x82y.log
│   └── x82z.log
├── backups
├── CHANGELOG.md
├── claude-code-autopilot
├── CLAUDE.md
├── CONTEXT_CLAUDE.md
├── DATABASE.md
├── DEPLOY.md
├── dist-release
│   ├── dscc-erickshaw-1.0.0.zip
│   ├── dscc-erickshaw-1.0.2.zip
│   └── dscc-erickshaw-w11.1-staging-20261128-0738.zip
├── docker-compose.prod.yml
├── docker-compose.yml
├── docs
│   ├── ai
│   │   └── eval
│   │       ├── questions_v1.csv
│   │       ├── questions_v1.yaml
│   │       └── README.md
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── archive
│   │   ├── CLAUDE_CODE_PLAYBOOK.md
│   │   ├── handoff-log.md
│   │   ├── HOW_TO_USE.md
│   │   ├── old-X8.2-notification-defaults.md
│   │   ├── STATUS-before-X.md
│   │   └── TODO-before-X.md
│   ├── BUSINESS_RULES.md
│   ├── DECISIONS.md
│   ├── DEPLOY_SPECTRUMBD.md
│   ├── design
│   │   └── dscc-dashboard.html
│   ├── dscc.png
│   ├── geo
│   │   ├── derived
│   │   │   ├── areas_draft.xlsx
│   │   │   ├── preview.html
│   │   │   └── wards_traced.geojson -> ../../../backend/apps/geo/fixtures/wards.dscc_map_traced.geojson
│   │   ├── README.md
│   │   └── source
│   │       ├── bdg_admin_boundaries.geojson
│   │       └── DSCC_E-Rickshaw_Zone_Map_2026.pdf
│   ├── GLOSSARY.md
│   ├── images
│   │   ├── backup
│   │   │   └── erickshaw-icon.svg
│   │   ├── dscc-logo.png
│   │   ├── erickshaw-icon.svg
│   │   └── police_logo.png
│   ├── integrations
│   │   └── PAYMENTS.md
│   ├── legal
│   │   ├── README.md
│   │   ├── SRO-384-Law-2026-english-translation-and-notes.txt
│   │   └── SRO-384-Law-2026-e-rickshaw-rules-bn.pdf
│   ├── PROJECT_STRUCTURE.md
│   ├── prompts
│   │   ├── H1-public-homepage.md
│   │   ├── old-X8.2-notification-defaults.md
│   │   ├── README.md
│   │   ├── W0.1-clean-baseline-reset.md
│   │   ├── W0.2-rebaseline-docs.md
│   │   ├── W11.1-reports-builder.md
│   │   ├── W1.1-organisations-scoped-roles.md
│   │   ├── W1.2-settings-split.md
│   │   ├── W1.3-branding-header-two-ports.md
│   │   ├── W2.1-citizen-accounts.md
│   │   ├── W2.2-notification-matrix-sms.md
│   │   ├── W3.1-payees-channels.md
│   │   ├── W3.2-finance-operations.md
│   │   ├── W4.1-manufacturer-portal.md
│   │   ├── W4.2-chassis-approval.md
│   │   ├── W5.1-workflow-engine-new-flow.md
│   │   ├── W5.2-buy-form.md
│   │   ├── W5.3-form1-application.md
│   │   ├── W6.1-police-routing-booking.md
│   │   ├── W6.2-inspection-countersign-form4.md
│   │   ├── W6.3-fitness-renewal-police-views.md
│   │   ├── W7.1-registration-fee-dscc-decision.md
│   │   ├── W7.2-issuance-collection-otp.md
│   │   ├── W8.1-services-after-registration.md
│   │   ├── W8.2-renewals-registration-actions.md
│   │   ├── X0.1-merge-and-clean.md
│   │   ├── X0.2-shared-memory-two-accounts.md
│   │   ├── X0.3-revision-x-rules-cleanup.md
│   │   ├── X1.1-security-and-counting.md
│   │   ├── X1.2-garage-integrity.md
│   │   ├── X1.3-enforcement-money.md
│   │   ├── X1.4-loose-ends.md
│   │   ├── X1.5-close-w8-w11-docs-true.md
│   │   ├── X2.1-no-masking.md
│   │   ├── X2.2-registration-changes.md
│   │   ├── X2.3-counter-payments.md
│   │   ├── X2.4-blue-book-bangla.md
│   │   ├── X2.5-city-identity.md
│   │   ├── X2.6-nid-limits-hub-nid-portal.md
│   │   ├── X3.1-licence-core.md
│   │   ├── X3.2-licence-applications.md
│   │   ├── X3.3-appointments-checklists.md
│   │   ├── X3.4-committees.md
│   │   ├── X3.5-modules-menu-settings.md
│   │   ├── X4.1-cases-and-fines.md
│   │   ├── X4.2-accidents-and-records.md
│   │   ├── X5.1-manufacturer-application.md
│   │   ├── X5.2-manufacturer-committee-licence.md
│   │   ├── X5.3-renewal-models-quota.md
│   │   ├── X5.4-chassis-protection.md
│   │   ├── X5.5-manufacturer-reports.md
│   │   ├── X6.1-driving-application-learner.md
│   │   ├── X6.2-driving-exam.md
│   │   ├── X6.3-driving-licence-lifecycle.md
│   │   ├── X7.1-garage-charging-application.md
│   │   ├── X7.2-garage-site-visit-licence.md
│   │   ├── X7.3-garage-registration-integration.md
│   │   ├── X8.1-prebuilt-reports.md
│   │   ├── X8.2-bulk-sms-sendmysms.md
│   │   ├── X9.1-end-to-end.md
│   │   ├── X9.1-PLAN.md
│   │   ├── X9.2-starter-data-manuals-docs.md
│   │   ├── X_PLAYBOOK.md
│   │   └── X_README.md
│   ├── RBAC.md
│   ├── reports
│   │   ├── audit-phase-W1.md
│   │   ├── audit-phase-W2.md
│   │   ├── audit-phase-W3.md
│   │   ├── audit-phase-W4.md
│   │   ├── audit-phase-W5.md
│   │   ├── audit-phase-W6.md
│   │   ├── audit-phase-W7.md
│   │   ├── audit-phase-W8.md
│   │   ├── audit-phase-X0.md
│   │   ├── audit-phase-X1.md
│   │   ├── audit-phase-X2.md
│   │   ├── audit-phase-X3.md
│   │   ├── audit-phase-X4.md
│   │   ├── audit-phase-X5.md
│   │   ├── audit-phase-X6.md
│   │   ├── audit-phase-X7.md
│   │   ├── check-W8.1-W11.1.md
│   │   ├── DISCOVERY-1-state.md
│   │   ├── DISCOVERY-2-code.md
│   │   ├── review-X8.1.md
│   │   └── SYSTEM_INVENTORY.md
│   ├── REVISION_R.md
│   ├── REVISION_W.md
│   ├── REVISION_X.md
│   ├── rules
│   │   ├── backside_photo.jpeg
│   │   └── README.md
│   ├── SECURITY.md
│   ├── TESTING.md
│   ├── UI_GUIDE.md
│   └── WORKPLAN.md
├── frontend
│   ├── citizen
│   │   └── index.html
│   ├── components.json
│   ├── coverage
│   │   ├── apps
│   │   │   ├── citizen
│   │   │   ├── field
│   │   │   └── officer
│   │   ├── assets
│   │   │   ├── dscc-logo.png.html
│   │   │   ├── index.html
│   │   │   └── police-logo.webp.html
│   │   ├── base.css
│   │   ├── block-navigation.js
│   │   ├── favicon.png
│   │   ├── features
│   │   │   ├── appeals
│   │   │   ├── applications
│   │   │   ├── appointments
│   │   │   ├── approvals
│   │   │   ├── audit
│   │   │   ├── chassis
│   │   │   ├── checklists
│   │   │   ├── citizen
│   │   │   ├── committees
│   │   │   ├── dashboard
│   │   │   ├── drivers
│   │   │   ├── enforcement
│   │   │   ├── files
│   │   │   ├── finance
│   │   │   ├── fitness
│   │   │   ├── garages
│   │   │   ├── geo
│   │   │   ├── iam
│   │   │   ├── licenceApps
│   │   │   ├── licences
│   │   │   ├── manufacturer
│   │   │   ├── manufacturing
│   │   │   ├── map
│   │   │   ├── modules
│   │   │   ├── notify
│   │   │   ├── offices
│   │   │   ├── owners
│   │   │   ├── person
│   │   │   ├── police
│   │   │   ├── profiles
│   │   │   ├── qr
│   │   │   ├── registration
│   │   │   ├── reports
│   │   │   ├── roles
│   │   │   ├── settings
│   │   │   ├── staffProfile
│   │   │   ├── users
│   │   │   └── vehicles
│   │   ├── index.html
│   │   ├── lcov.info
│   │   ├── lcov-report
│   │   │   ├── apps
│   │   │   ├── assets
│   │   │   ├── base.css
│   │   │   ├── block-navigation.js
│   │   │   ├── favicon.png
│   │   │   ├── features
│   │   │   ├── index.html
│   │   │   ├── locales
│   │   │   ├── prettify.css
│   │   │   ├── prettify.js
│   │   │   ├── readex-pro-license.txt
│   │   │   ├── readex-pro.woff2
│   │   │   ├── shared
│   │   │   ├── sort-arrow-sprite.png
│   │   │   ├── sorter.js
│   │   │   └── theme.js
│   │   ├── locales
│   │   │   ├── bn
│   │   │   └── en
│   │   ├── prettify.css
│   │   ├── prettify.js
│   │   ├── readex-pro-license.txt
│   │   ├── readex-pro.woff2
│   │   ├── shared
│   │   │   ├── actAs
│   │   │   ├── api
│   │   │   ├── AppProviders.tsx.html
│   │   │   ├── auth
│   │   │   ├── charts
│   │   │   ├── city
│   │   │   ├── components
│   │   │   ├── ErrorBoundary.tsx.html
│   │   │   ├── files
│   │   │   ├── i18n
│   │   │   ├── index.html
│   │   │   ├── layout
│   │   │   ├── map
│   │   │   ├── mountApp.tsx.html
│   │   │   ├── pages
│   │   │   ├── theme
│   │   │   ├── useBackendStatus.ts.html
│   │   │   └── utils
│   │   ├── sort-arrow-sprite.png
│   │   ├── sorter.js
│   │   └── theme.js
│   ├── dist
│   │   ├── assets
│   │   │   ├── accidentApi-B6qGuNn4.js
│   │   │   ├── AccidentDetailPage-sQH0lsDq.js
│   │   │   ├── AccidentFormPage-_1rHj815.js
│   │   │   ├── AccidentsPage-CJ8ZfnWD.js
│   │   │   ├── AcknowledgementPage-GmzxCH_V.js
│   │   │   ├── ActAs-BOPtmc9S.js
│   │   │   ├── addressApi-DpNd-Ajf.js
│   │   │   ├── address-CKUj0AKo.js
│   │   │   ├── appealApi-D138RW27.js
│   │   │   ├── AppealDecisionPage-3i5CchfJ.js
│   │   │   ├── AppealsPage-BGQlIMwY.js
│   │   │   ├── AppHistory-DI5RYwKK.js
│   │   │   ├── applicationApi-CYDbeupj.js
│   │   │   ├── applicationApi-XQawHcSE.js
│   │   │   ├── ApplicationDetailPage-cDGll-4u.js
│   │   │   ├── ApplicationDetailPage-jajllpUi.js
│   │   │   ├── ApplicationPaymentsPanel-DC0xxOt5.js
│   │   │   ├── ApplicationsPage-c9MnM98l.js
│   │   │   ├── ApplicationsPage-CNcN-hhc.js
│   │   │   ├── ApplyChooserPage-C9NLGu6d.js
│   │   │   ├── ApplyPage-CbI4Z6zs.js
│   │   │   ├── ApplyWizardPage-BgqGncCO.js
│   │   │   ├── appointmentApi-D6uyPzvg.js
│   │   │   ├── AppointmentCard-DH4K23eO.js
│   │   │   ├── AppointmentPanel-C1MTUkGM.js
│   │   │   ├── AppointmentsPage-YDzneRHY.js
│   │   │   ├── AuditLogPage-Do4eveQR.js
│   │   │   ├── BaseMap-D7XB3Ry9.js
│   │   │   ├── BaseMap-vh-t_kPv.css
│   │   │   ├── BatteryFields-ETUPD-PY.js
│   │   │   ├── BookingsPage-5Rpd7EJ_.js
│   │   │   ├── button-BZTsUZEy.js
│   │   │   ├── CalendarPage-D6hJPfg5.js
│   │   │   ├── Can-Bh0KN1Ui.js
│   │   │   ├── CardSettingsPage-3_dvBp1J.js
│   │   │   ├── CaseDetailPage-DsAb7YZh.js
│   │   │   ├── CertificateActions-IvhV-DiD.js
│   │   │   ├── CertificateChip-DEJqp9TN.js
│   │   │   ├── ChangeVersionDialog-BZDIU99k.js
│   │   │   ├── ChargingPointsPage-BD7Cypfg.js
│   │   │   ├── charts-Cfad7AY0.js
│   │   │   ├── chassisApi-B3L3mPe1.js
│   │   │   ├── ChassisDetailPage-D8OV_TLm.js
│   │   │   ├── ChassisListPage-BxYN9BcE.js
│   │   │   ├── ChassisReviewPage-Hb1hJYDF.js
│   │   │   ├── ChassisStatusChip-DiQltJko.js
│   │   │   ├── checklistApi-3pUwzSEr.js
│   │   │   ├── ChecklistPage-BAlaDr-3.js
│   │   │   ├── ChecklistPanel-Dm9t_hBJ.js
│   │   │   ├── ChecklistRunPage-CXZw9rUq.js
│   │   │   ├── ChecklistRunsPage-CPcG-c06.js
│   │   │   ├── ChecklistTemplatesPage-Du2aoiHb.js
│   │   │   ├── CircleMarker-NXcILzTv.js
│   │   │   ├── citizenApi-6CiA1Bki.js
│   │   │   ├── CitizenCasesPage-Cp5qFCuH.js
│   │   │   ├── CitizenDuesPage-C3PuWvH2.js
│   │   │   ├── citizen-Jf5mMEpC.js
│   │   │   ├── client-B7vviK_x.js
│   │   │   ├── cn-B0ZHB6KW.js
│   │   │   ├── CodeForms-DVNCPQeA.js
│   │   │   ├── committeeApi-DgRvpxY5.js
│   │   │   ├── CommitteeInboxPage-CeW1X_mo.js
│   │   │   ├── CommitteeRoundPage-ifjR8bmX.js
│   │   │   ├── CommitteesPage-DUBYoIjG.js
│   │   │   ├── components-BrPN9_gn.js
│   │   │   ├── components-BTWFWFwh.js
│   │   │   ├── ConfirmDialog-ByxFZWe8.js
│   │   │   ├── core-DvrZYHFd.js
│   │   │   ├── CounterDayPage-BgH3r5mS.js
│   │   │   ├── CounterPaymentPage-hwI1YOTp.js
│   │   │   ├── createLucideIcon-PD9PbcQ4.js
│   │   │   ├── createSeriesData-DtZwOOuT.js
│   │   │   ├── customGraphicKeyframeAnimation-CS9FO5zr.js
│   │   │   ├── DashboardPage-BOFzB3MQ.js
│   │   │   ├── DashboardPage-D6Vn087p.js
│   │   │   ├── DataTable-D5k5-FKO.js
│   │   │   ├── dates-BP2ruBq0.js
│   │   │   ├── DevUploadPage-CsicOghJ.js
│   │   │   ├── dialog-CKPhlYbC.js
│   │   │   ├── dist-DMhOzW-c.js
│   │   │   ├── DocumentGallery-DGxWXtcv.js
│   │   │   ├── DocumentViewer-DT36eTZy.js
│   │   │   ├── drafts-DjboWV2I.js
│   │   │   ├── DrilldownListPage-CS6ZcqDT.js
│   │   │   ├── DriverProfilePage-QkOwB2Wh.js
│   │   │   ├── DriversPage-Dn-09uvI.js
│   │   │   ├── DrivingCounterPage-hJlQt7qO.js
│   │   │   ├── DrivingExamPage-B9gpvdYo.js
│   │   │   ├── dscc-logo-n-Yb8zqf.png
│   │   │   ├── EmptyState-D7CR3eXP.js
│   │   │   ├── enforcementApi-CjR2r0r-.js
│   │   │   ├── EnforcementHistory-CxSoiD2S.js
│   │   │   ├── EnforcementPage-DuU4w28e.js
│   │   │   ├── ErrorPages-DwO9ExAM.js
│   │   │   ├── ErrorPages-ehP9yCZZ.css
│   │   │   ├── ExportPanel-lPo3Rf4y.js
│   │   │   ├── FeeBreakdown-CvtOgCbe.js
│   │   │   ├── FeesPage-DTnLlXkm.js
│   │   │   ├── fields-Bg4lOymp.js
│   │   │   ├── fields-BphxscRs.js
│   │   │   ├── fields-DPppIZQv.js
│   │   │   ├── field-SP_RBONN.js
│   │   │   ├── FileCaseButton-3tsfDJHg.js
│   │   │   ├── FileCasePage-iZNvN-pM.js
│   │   │   ├── FileUpload-Cm_GSQyg.js
│   │   │   ├── financeApi-BTtPz_r0.js
│   │   │   ├── fitnessApi-Z2yCuunH.js
│   │   │   ├── FitnessPage-BcBQ8fhk.js
│   │   │   ├── FixedReportPage-DMD19CQd.js
│   │   │   ├── FleetMapPage-DTPCXyM-.js
│   │   │   ├── FleetMastersPage-DoE7fzaV.js
│   │   │   ├── ForgotPasswordPage-DnkFNLNh.js
│   │   │   ├── FormsOutsideSystemPage-DqcdrfCh.js
│   │   │   ├── GarageCounterPage-DGZX5ETX.js
│   │   │   ├── GarageForm-Bvc8Mj02.js
│   │   │   ├── GarageSiteVisitPage-DH2H3zGf.js
│   │   │   ├── GaragesPage-BTgelp6X.js
│   │   │   ├── geoApi-CmSh6X7_.js
│   │   │   ├── geo-CMXUzg9c.js
│   │   │   ├── GeographyPage-YFTX_7JM.js
│   │   │   ├── GeoJSON-C0kpC_rD.js
│   │   │   ├── GeoJsonLayer-Cw2TFiER.js
│   │   │   ├── graphic-DqzZPqo2.js
│   │   │   ├── hind-siliguri-bengali-400-normal-qtENw2Fc.woff
│   │   │   ├── hind-siliguri-bengali-400-normal-rHQ7AW0H.woff2
│   │   │   ├── hind-siliguri-bengali-500-normal-CDy0O77J.woff
│   │   │   ├── hind-siliguri-bengali-500-normal-UuhTmLlo.woff2
│   │   │   ├── hind-siliguri-bengali-600-normal-DLZF4s8q.woff2
│   │   │   ├── hind-siliguri-bengali-600-normal-D_VSXRuy.woff
│   │   │   ├── hind-siliguri-bengali-700-normal-CeVCCB8W.woff
│   │   │   ├── hind-siliguri-bengali-700-normal-FVd7rFqZ.woff2
│   │   │   ├── hind-siliguri-latin-400-normal-B2m00w2e.woff
│   │   │   ├── hind-siliguri-latin-400-normal-esES0U7a.woff2
│   │   │   ├── hind-siliguri-latin-500-normal-6-4w_u8d.woff
│   │   │   ├── hind-siliguri-latin-500-normal-S8HLIV69.woff2
│   │   │   ├── hind-siliguri-latin-600-normal-Cgt-s7Wl.woff
│   │   │   ├── hind-siliguri-latin-600-normal-DHrLfb92.woff2
│   │   │   ├── hind-siliguri-latin-700-normal-DO_14aHP.woff2
│   │   │   ├── hind-siliguri-latin-700-normal-z30-k5TQ.woff
│   │   │   ├── hind-siliguri-latin-ext-400-normal-BPdlAeTO.woff
│   │   │   ├── hind-siliguri-latin-ext-400-normal-EIcpWxdl.woff2
│   │   │   ├── hind-siliguri-latin-ext-500-normal-BnuUACUj.woff
│   │   │   ├── hind-siliguri-latin-ext-500-normal-BzNTYs89.woff2
│   │   │   ├── hind-siliguri-latin-ext-600-normal-BE5fbvrE.woff2
│   │   │   ├── hind-siliguri-latin-ext-600-normal-Cohm2Dtr.woff
│   │   │   ├── hind-siliguri-latin-ext-700-normal-AcGW2CvL.woff
│   │   │   ├── hind-siliguri-latin-ext-700-normal-DrXhL2wd.woff2
│   │   │   ├── HomePage-CmS8m50r.js
│   │   │   ├── hooks-6tZ3FYAB.js
│   │   │   ├── iamApi-asWzZlW1.js
│   │   │   ├── InboxPage-Dyc-YPSS.js
│   │   │   ├── InspectionPage-BiJGcSaZ.js
│   │   │   ├── InvoiceChips-CPzCnPaI.js
│   │   │   ├── KpiRow-BCk0iALf.js
│   │   │   ├── KpiTile-DF4yx78E.js
│   │   │   ├── label-BrApjv2G.js
│   │   │   ├── LandingPage-SKIeXfKX.js
│   │   │   ├── licenceAppApi-CU9-nJVj.js
│   │   │   ├── LicenceApplicationPage-BW-WOAxs.js
│   │   │   ├── LicenceAppReviewPage-AjSeVS8y.js
│   │   │   ├── LicenceBanner-NcdphH_s.js
│   │   │   ├── LicenceProfilePage-BwjZgZlA.js
│   │   │   ├── LicencesPage-DVDxmJC-.js
│   │   │   ├── listAll-w-pB5HLR.js
│   │   │   ├── LocationPicker-BeSX1cKI.js
│   │   │   ├── LoginEventsPage-Z_v94mvI.js
│   │   │   ├── LoginEventsTable-Dm5bpEKG.js
│   │   │   ├── ManufacturerApplicationPage-CIamBbeB.js
│   │   │   ├── ManufacturerChassisPage-DII9vMZQ.js
│   │   │   ├── ManufacturerImportPage-r6oBdkHS.js
│   │   │   ├── ManufacturerModelsPage-CTabG8_3.js
│   │   │   ├── ManufacturerProductionPage-DcG-hzWI.js
│   │   │   ├── ManufacturerSections-DUVcP7Vl.js
│   │   │   ├── manufacturingApi-C23nMjeI.js
│   │   │   ├── MapPage-Cpjiw9Ki.js
│   │   │   ├── MapPage-GIXaehag.css
│   │   │   ├── Messages-B5qrGAKE.js
│   │   │   ├── MineTabPage-vS99J9hl.js
│   │   │   ├── ModuleLandingPage-BZcNvHir.js
│   │   │   ├── MushakPage-qTc47b9H.js
│   │   │   ├── MyLicencesPage-B9WDL7i_.js
│   │   │   ├── MyPaymentsPage-BuG_3GQL.js
│   │   │   ├── MyProfilePage-C_MgF006.js
│   │   │   ├── NidCheckPanel-rCf1L7zB.js
│   │   │   ├── NidInput-BVkQZAz8.js
│   │   │   ├── NidLimitCard-BGouuVbC.js
│   │   │   ├── NidValue-DJjR85IX.js
│   │   │   ├── NotificationMatrixPage-CqpF5Exo.js
│   │   │   ├── NotificationSettingsPage-CiQrE0f6.js
│   │   │   ├── NotificationsPage-wc24iPzB.js
│   │   │   ├── NumberFormatPage-DL5pEo97.js
│   │   │   ├── OffencesPage-urToUyPW.js
│   │   │   ├── officer-DiMCRxpi.js
│   │   │   ├── OfficesPage-zguhT5Wx.js
│   │   │   ├── opsApi-DXqwjsOi.js
│   │   │   ├── OwnerProfilePage-dkAaSlbr.js
│   │   │   ├── OwnersPage-Ba5ak3lg.js
│   │   │   ├── ParkingAreasPage-DMDqKI92.js
│   │   │   ├── parseGeoJson-BoihHNTo.js
│   │   │   ├── PayInvoicePage-IivzoUGy.js
│   │   │   ├── paymentApi-UwXz061p.js
│   │   │   ├── PaymentChips-pURfvEKa.js
│   │   │   ├── PaymentReturnPage-BIapdx7b.js
│   │   │   ├── PaymentsPage-9cxKGBKd.js
│   │   │   ├── personApi-By15clK2.js
│   │   │   ├── PersonCreatePage-DGGlojai.js
│   │   │   ├── PersonDetailPage-C1d7-YUo.js
│   │   │   ├── PersonEditPage-DHT0s9YZ.js
│   │   │   ├── PersonFacts-CiHr7vQb.js
│   │   │   ├── PersonForm-s_z-8nZq.js
│   │   │   ├── PersonListPage-CLJS8pNd.js
│   │   │   ├── PersonPicker-BzDenVxE.js
│   │   │   ├── PhotoThumb--dWHykuK.js
│   │   │   ├── placeApi-CawBW5a8.js
│   │   │   ├── PlaceFormPages-JFqJ_hS-.js
│   │   │   ├── PlacesLayer-Dd19DHSX.js
│   │   │   ├── PlacesPage-DJoyCwm1.js
│   │   │   ├── PlacesPage-x0sEuyym.js
│   │   │   ├── PlateSettingsPage-XapRz4vq.js
│   │   │   ├── policeApi-BC2KulYQ.js
│   │   │   ├── police-logo-D3QfcId3.webp
│   │   │   ├── PolicyEditorPage-Ev0hTiF_.js
│   │   │   ├── Popup-jfG3HRX5.js
│   │   │   ├── ProfilePage-SDhR_jHG.js
│   │   │   ├── QrLandingPage-Bl-sudqC.js
│   │   │   ├── quota-DAGcxg8e.js
│   │   │   ├── react-dom-pNAK8SS-.js
│   │   │   ├── react-oidc-context-BNIsDGXZ.js
│   │   │   ├── ReconciliationPage-D90C_a4R.js
│   │   │   ├── RecordPaymentForm-DpSpnpQj.js
│   │   │   ├── RefundsPage-Dkhx0lAA.js
│   │   │   ├── RegisterPage-MYSmuJRy.js
│   │   │   ├── registrationApi-jodDojpG.js
│   │   │   ├── RegistrationCard-CeYi_Lyi.js
│   │   │   ├── RegistrationsPage-EP8zNSS_.js
│   │   │   ├── renderers-B992Xosa.js
│   │   │   ├── ReportBuilderPage-CeIGF3ez.js
│   │   │   ├── reportsApi-RRRagdp_.js
│   │   │   ├── ReportsPage-cVwedgGH.js
│   │   │   ├── RevenueByPayeePage-DqfDXNqQ.js
│   │   │   ├── RevenuePage-uPmikdwy.js
│   │   │   ├── RoleEditorPage-DlrY0d4Q.js
│   │   │   ├── RolesPage-CURUmypA.js
│   │   │   ├── rolldown-runtime-XKyaHtl9.js
│   │   │   ├── RulesPage-DEwVtlkR.js
│   │   │   ├── schemas-Deh2WEpk.js
│   │   │   ├── ServiceRequestDialog-ChqA-717.js
│   │   │   ├── SetPasswordPage-BXO_5TPp.js
│   │   │   ├── settingsApi-Bz2SjSkK.js
│   │   │   ├── SettingsHubPage-DEO6Pa7w.js
│   │   │   ├── SetupPage-BqFB5IQ_.js
│   │   │   ├── sheet-BKoK3Toj.js
│   │   │   ├── SignatorySettingsPage-Br6ssVyp.js
│   │   │   ├── SimilarPeople-KVVGjq7K.js
│   │   │   ├── SlaChip-D9wiR0Gg.js
│   │   │   ├── SlotsPage-Dl0ueaeU.js
│   │   │   ├── SmsLogPage-Bwc5FeW0.js
│   │   │   ├── SmsOutboxPage-B7Qz-PGG.js
│   │   │   ├── SpeedometersPage-BDzuwKVz.js
│   │   │   ├── StaffImage-CqrC0gyf.js
│   │   │   ├── StaffProfileForm-CLwON6Qd.js
│   │   │   ├── StateChip-x70mcbxt.js
│   │   │   ├── states-CI96X7F-.js
│   │   │   ├── status-BZKpZCg8.js
│   │   │   ├── StatusChip-BbcjqUJg.js
│   │   │   ├── status-DEYQr6bv.js
│   │   │   ├── StatusWordChip-BMGXiFtT.js
│   │   │   ├── SubmittedPage-BnV0wGW4.js
│   │   │   ├── tabs-aKEqtY9S.js
│   │   │   ├── TaskReviewPage-7be8VewE.js
│   │   │   ├── TaxPage-CVTSzc3d.js
│   │   │   ├── Tooltip-COyWozpg.js
│   │   │   ├── triangle-exclamation-point-BtxW6RIe.js
│   │   │   ├── types-803foAQr.js
│   │   │   ├── types-C1BeFnLV.js
│   │   │   ├── types-CfjTxyhD.js
│   │   │   ├── types-DBFlyxXH.js
│   │   │   ├── types-DOiwQW1x.js
│   │   │   ├── upload-C8qe_Vnp.js
│   │   │   ├── useDashboardFilters-D6tuj9tz.js
│   │   │   ├── useFileUrl-2HTV-ZXQ.js
│   │   │   ├── useMutation-VtswQp5u.js
│   │   │   ├── useQuery-CVxmrR0n.js
│   │   │   ├── UserCreatePage-Bp693LA-.js
│   │   │   ├── UserDetailPage-DmFiJaCj.js
│   │   │   ├── UserForm-CMmlKONO.js
│   │   │   ├── UsersPage-CjmCXe0G.js
│   │   │   ├── vehicleApi-r9wXTTOx.js
│   │   │   ├── VehicleCreatePage-DUdhbrTm.js
│   │   │   ├── VehicleEditPage-C7SgSL8K.js
│   │   │   ├── VehicleForm-C2FFEJPm.js
│   │   │   ├── VehicleProfilePage-C0a4_R5I.js
│   │   │   ├── VehiclesPage-c85Swuca.js
│   │   │   ├── VersionList-BN87ytep.js
│   │   │   ├── withAuth-DMlWY0qp.js
│   │   │   ├── WizardPage-N4Ff7Yz7.js
│   │   │   ├── ZoneBadgesLayer-YIR-XjRt.js
│   │   │   ├── ZoneDashboardPage-DArs2KEt.js
│   │   │   ├── ZoneGarageStep-3W8JoTWo.js
│   │   │   ├── ZoneIndexPage-CZjRnR7_.js
│   │   │   ├── ZoneLayer-DlyLGsvn.js
│   │   │   └── ZoneSwatch-D4bKnl3e.js
│   │   ├── citizen
│   │   │   └── index.html
│   │   ├── field
│   │   │   └── index.html
│   │   └── officer
│   │       └── index.html
│   ├── Dockerfile
│   ├── Dockerfile.prod
│   ├── Dockerfile.prod.dockerignore
│   ├── e2e
│   │   ├── appeals.spec.ts
│   │   ├── applications.spec.ts
│   │   ├── approvals.spec.ts
│   │   ├── auth-citizen.spec.ts
│   │   ├── auth-guard.spec.ts
│   │   ├── auth-lockout.spec.ts
│   │   ├── auth-staff.spec.ts
│   │   ├── auth-totp.spec.ts
│   │   ├── billing.spec.ts
│   │   ├── channels.spec.ts
│   │   ├── citizen-apply.spec.ts
│   │   ├── counter-payments.spec.ts
│   │   ├── dashboard.spec.ts
│   │   ├── driving-exam.spec.ts
│   │   ├── enforcement-qr.spec.ts
│   │   ├── files-audit.spec.ts
│   │   ├── fitness.spec.ts
│   │   ├── fleet.spec.ts
│   │   ├── forms.spec.ts
│   │   ├── geo.spec.ts
│   │   ├── global-setup.ts
│   │   ├── helpers.ts
│   │   ├── homepage.spec.ts
│   │   ├── images.ts
│   │   ├── licensing.spec.ts
│   │   ├── manufacturer.spec.ts
│   │   ├── map.spec.ts
│   │   ├── notifications.spec.ts
│   │   ├── payments.spec.ts
│   │   ├── person.spec.ts
│   │   ├── profiles.spec.ts
│   │   ├── rbac.spec.ts
│   │   ├── README.md
│   │   ├── receipt-page.spec.ts
│   │   ├── settings.spec.ts
│   │   ├── shell.spec.ts
│   │   ├── two-ports.spec.ts
│   │   └── workflow-helpers.ts
│   ├── eslint.config.js
│   ├── field
│   │   └── index.html
│   ├── node_modules
│   │   ├── acorn
│   │   │   ├── bin
│   │   │   ├── CHANGELOG.md
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── acorn-jsx
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── xhtml.js
│   │   ├── @adobe
│   │   │   └── css-tools
│   │   ├── agent-base
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── ansi-colors
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── symbols.js
│   │   │   └── types
│   │   ├── ansi-regex
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── ansi-styles
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── argparse
│   │   │   ├── argparse.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── aria-hidden
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── aria-query
│   │   │   ├── CHANGELOG.md
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── array-buffer-byte-length
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── arraybuffer.prototype.slice
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── array-includes
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.d.ts
│   │   │   ├── implementation.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.d.ts
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.d.ts
│   │   │   ├── shim.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── array.prototype.flat
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── array.prototype.flatmap
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── assertion-error
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── ast-types-flow
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── ast-v8-to-istanbul
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── node_modules
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── async-function
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.mts
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── index.mjs
│   │   │   ├── legacy.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── require.mjs
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── available-typed-arrays
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── axe-core
│   │   │   ├── axe.d.ts
│   │   │   ├── axe.js
│   │   │   ├── axe.min.js
│   │   │   ├── gather-internals.js
│   │   │   ├── LICENSE
│   │   │   ├── LICENSE-3RD-PARTY.txt
│   │   │   ├── locales
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── sri-history.json
│   │   ├── axobject-query
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @babel
│   │   │   ├── code-frame
│   │   │   ├── compat-data
│   │   │   ├── core
│   │   │   ├── generator
│   │   │   ├── helper-compilation-targets
│   │   │   ├── helper-globals
│   │   │   ├── helper-module-imports
│   │   │   ├── helper-module-transforms
│   │   │   ├── helpers
│   │   │   ├── helper-string-parser
│   │   │   ├── helper-validator-identifier
│   │   │   ├── helper-validator-option
│   │   │   ├── parser
│   │   │   ├── runtime
│   │   │   ├── template
│   │   │   ├── traverse
│   │   │   └── types
│   │   ├── balanced-match
│   │   │   ├── index.js
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── baseline-browser-mapping
│   │   │   ├── dist
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @bcoe
│   │   │   └── v8-coverage
│   │   ├── bcp-47
│   │   │   ├── index.d.ts
│   │   │   ├── index.d.ts.map
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── bcp-47-match
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── brace-expansion
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── browserslist
│   │   │   ├── browser.js
│   │   │   ├── cli.js
│   │   │   ├── error.d.ts
│   │   │   ├── error.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── node.js
│   │   │   ├── package.json
│   │   │   ├── parse.js
│   │   │   └── README.md
│   │   ├── call-bind
│   │   │   ├── callBound.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── call-bind-apply-helpers
│   │   │   ├── actualApply.d.ts
│   │   │   ├── actualApply.js
│   │   │   ├── applyBind.d.ts
│   │   │   ├── applyBind.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── functionApply.d.ts
│   │   │   ├── functionApply.js
│   │   │   ├── functionCall.d.ts
│   │   │   ├── functionCall.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── reflectApply.d.ts
│   │   │   ├── reflectApply.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── call-bound
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── callsites
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── caniuse-lite
│   │   │   ├── data
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── chai
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── register-assert.js
│   │   │   ├── register-expect.js
│   │   │   └── register-should.js
│   │   ├── chalk
│   │   │   ├── index.d.ts
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   ├── readme.md
│   │   │   └── source
│   │   ├── change-case
│   │   │   ├── dist
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── class-variance-authority
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── clsx
│   │   │   ├── clsx.d.mts
│   │   │   ├── clsx.d.ts
│   │   │   ├── dist
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── cn
│   │   │   ├── bin
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── color-convert
│   │   │   ├── CHANGELOG.md
│   │   │   ├── conversions.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── route.js
│   │   ├── colorette
│   │   │   ├── index.cjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── color-name
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── concat-map
│   │   │   ├── example
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.markdown
│   │   │   └── test
│   │   ├── convert-source-map
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── cookie-es
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── copy-anything
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @corvu
│   │   │   └── utils
│   │   ├── cross-spawn
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── css.escape
│   │   │   ├── css.escape.js
│   │   │   ├── LICENSE-MIT.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── csstype
│   │   │   ├── index.d.ts
│   │   │   ├── index.js.flow
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── damerau-levenshtein
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── scripts
│   │   │   └── test
│   │   ├── data-urls
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── data-view-buffer
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── data-view-byte-length
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── data-view-byte-offset
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── debug
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── decimal.js
│   │   │   ├── decimal.d.ts
│   │   │   ├── decimal.js
│   │   │   ├── decimal.mjs
│   │   │   ├── LICENCE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── deep-is
│   │   │   ├── example
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.markdown
│   │   │   └── test
│   │   ├── define-data-property
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── define-properties
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── dequal
│   │   │   ├── dist
│   │   │   ├── index.d.ts
│   │   │   ├── license
│   │   │   ├── lite
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── detect-libc
│   │   │   ├── index.d.ts
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── detect-node-es
│   │   │   ├── es5
│   │   │   ├── esm
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── Readme.md
│   │   ├── dom-accessibility-api
│   │   │   ├── dist
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── dunder-proto
│   │   │   ├── CHANGELOG.md
│   │   │   ├── get.d.ts
│   │   │   ├── get.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── set.d.ts
│   │   │   ├── set.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── echarts
│   │   │   ├── asset
│   │   │   ├── charts.d.ts
│   │   │   ├── charts.js
│   │   │   ├── components.d.ts
│   │   │   ├── components.js
│   │   │   ├── core.d.ts
│   │   │   ├── core.js
│   │   │   ├── dist
│   │   │   ├── extension
│   │   │   ├── features.d.ts
│   │   │   ├── features.js
│   │   │   ├── i18n
│   │   │   ├── index.blank.js
│   │   │   ├── index.common.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── index.simple.js
│   │   │   ├── KEYS
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── licenses
│   │   │   ├── node_modules
│   │   │   ├── NOTICE
│   │   │   ├── package.json
│   │   │   ├── package.README.md
│   │   │   ├── README.md
│   │   │   ├── renderers.d.ts
│   │   │   ├── renderers.js
│   │   │   ├── ssr
│   │   │   ├── theme
│   │   │   └── types
│   │   ├── electron-to-chromium
│   │   │   ├── chromium-versions.js
│   │   │   ├── chromium-versions.json
│   │   │   ├── full-chromium-versions.js
│   │   │   ├── full-chromium-versions.json
│   │   │   ├── full-versions.js
│   │   │   ├── full-versions.json
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── versions.js
│   │   │   └── versions.json
│   │   ├── emoji-regex
│   │   │   ├── es2015
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE-MIT.txt
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── RGI_Emoji.d.ts
│   │   │   ├── RGI_Emoji.js
│   │   │   ├── text.d.ts
│   │   │   └── text.js
│   │   ├── enhanced-resolve
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── types
│   │   │   └── types.d.ts
│   │   ├── entities
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── readme.md
│   │   │   └── src
│   │   ├── es-abstract
│   │   │   ├── 2015
│   │   │   ├── 2016
│   │   │   ├── 2017
│   │   │   ├── 2018
│   │   │   ├── 2019
│   │   │   ├── 2020
│   │   │   ├── 2021
│   │   │   ├── 2022
│   │   │   ├── 2023
│   │   │   ├── 2024
│   │   │   ├── 2025
│   │   │   ├── 5
│   │   │   ├── CHANGELOG.md
│   │   │   ├── es2015.js
│   │   │   ├── es2016.js
│   │   │   ├── es2017.js
│   │   │   ├── es2018.js
│   │   │   ├── es2019.js
│   │   │   ├── es2020.js
│   │   │   ├── es2021.js
│   │   │   ├── es2022.js
│   │   │   ├── es2023.js
│   │   │   ├── es2024.js
│   │   │   ├── es2025.js
│   │   │   ├── es5.js
│   │   │   ├── es6.js
│   │   │   ├── es7.js
│   │   │   ├── eslint.config.mjs
│   │   │   ├── GetIntrinsic.js
│   │   │   ├── helpers
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── operations
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── es-abstract-get
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eslint.config.mjs
│   │   │   ├── Get.d.ts
│   │   │   ├── Get.js
│   │   │   ├── GetMethod.d.ts
│   │   │   ├── GetMethod.js
│   │   │   ├── GetV.d.ts
│   │   │   ├── GetV.js
│   │   │   ├── isPropertyKey.d.ts
│   │   │   ├── isPropertyKey.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── escalade
│   │   │   ├── dist
│   │   │   ├── index.d.mts
│   │   │   ├── index.d.ts
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   ├── readme.md
│   │   │   └── sync
│   │   ├── escape-string-regexp
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── es-define-property
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── es-errors
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eval.d.ts
│   │   │   ├── eval.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── range.d.ts
│   │   │   ├── range.js
│   │   │   ├── README.md
│   │   │   ├── ref.d.ts
│   │   │   ├── ref.js
│   │   │   ├── syntax.d.ts
│   │   │   ├── syntax.js
│   │   │   ├── test
│   │   │   ├── tsconfig.json
│   │   │   ├── type.d.ts
│   │   │   ├── type.js
│   │   │   ├── uri.d.ts
│   │   │   └── uri.js
│   │   ├── @eslint
│   │   │   ├── config-array
│   │   │   ├── config-helpers
│   │   │   ├── core
│   │   │   ├── eslintrc
│   │   │   ├── js
│   │   │   ├── object-schema
│   │   │   └── plugin-kit
│   │   ├── eslint
│   │   │   ├── bin
│   │   │   ├── conf
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── messages
│   │   │   ├── node_modules
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @eslint-community
│   │   │   ├── eslint-utils
│   │   │   └── regexpp
│   │   ├── eslint-config-prettier
│   │   │   ├── bin
│   │   │   ├── flat.d.ts
│   │   │   ├── flat.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── prettier.d.ts
│   │   │   ├── prettier.js
│   │   │   └── README.md
│   │   ├── eslint-plugin-jsx-a11y
│   │   │   ├── CHANGELOG.md
│   │   │   ├── docs
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── __mocks__
│   │   │   ├── node_modules
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── __tests__
│   │   ├── eslint-plugin-react-hooks
│   │   │   ├── cjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── eslint-plugin-react-refresh
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── eslint-scope
│   │   │   ├── dist
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── eslint-visitor-keys
│   │   │   ├── dist
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── es-module-lexer
│   │   │   ├── dist
│   │   │   ├── lexer.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── types
│   │   ├── es-object-atoms
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── isObject.d.ts
│   │   │   ├── isObject.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── RequireObjectCoercible.d.ts
│   │   │   ├── RequireObjectCoercible.js
│   │   │   ├── test
│   │   │   ├── ToObject.d.ts
│   │   │   ├── ToObject.js
│   │   │   └── tsconfig.json
│   │   ├── espree
│   │   │   ├── dist
│   │   │   ├── espree.js
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── esquery
│   │   │   ├── dist
│   │   │   ├── license.txt
│   │   │   ├── package.json
│   │   │   ├── parser.js
│   │   │   └── README.md
│   │   ├── esrecurse
│   │   │   ├── esrecurse.js
│   │   │   ├── gulpfile.babel.js
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── es-set-tostringtag
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── es-shim-unscopables
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── es-to-primitive
│   │   │   ├── CHANGELOG.md
│   │   │   ├── es2015.d.ts
│   │   │   ├── es2015.js
│   │   │   ├── es5.d.ts
│   │   │   ├── es5.js
│   │   │   ├── es6.d.ts
│   │   │   ├── es6.js
│   │   │   ├── eslint.config.mjs
│   │   │   ├── helpers
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── estraverse
│   │   │   ├── estraverse.js
│   │   │   ├── gulpfile.js
│   │   │   ├── LICENSE.BSD
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── estree-walker
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── src
│   │   │   └── types
│   │   ├── esutils
│   │   │   ├── lib
│   │   │   ├── LICENSE.BSD
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @exodus
│   │   │   └── bytes
│   │   ├── expect-type
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── SECURITY.md
│   │   ├── fast-deep-equal
│   │   │   ├── es6
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── react.d.ts
│   │   │   ├── react.js
│   │   │   └── README.md
│   │   ├── fast-json-stable-stringify
│   │   │   ├── benchmark
│   │   │   ├── example
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── fast-levenshtein
│   │   │   ├── levenshtein.js
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── fdir
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── file-entry-cache
│   │   │   ├── cache.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── find-up
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── flat-cache
│   │   │   ├── changelog.md
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── flatted
│   │   │   ├── cjs
│   │   │   ├── es.js
│   │   │   ├── esm
│   │   │   ├── esm.js
│   │   │   ├── golang
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── min.js
│   │   │   ├── package.json
│   │   │   ├── php
│   │   │   ├── python
│   │   │   ├── README.md
│   │   │   └── types
│   │   ├── @floating-ui
│   │   │   ├── core
│   │   │   ├── dom
│   │   │   ├── react-dom
│   │   │   └── utils
│   │   ├── @fontsource
│   │   │   └── hind-siliguri
│   │   ├── for-each
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── function-bind
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── function.prototype.name
│   │   │   ├── auto.d.ts
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eslint.config.mjs
│   │   │   ├── helpers
│   │   │   ├── implementation.d.ts
│   │   │   ├── implementation.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.d.ts
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.d.ts
│   │   │   ├── shim.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── functions-have-names
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── generator-function
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.mts
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── index.mjs
│   │   │   ├── legacy.js
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── require.mjs
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── gensync
│   │   │   ├── index.js
│   │   │   ├── index.js.flow
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── get-intrinsic
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── get-nonce
│   │   │   ├── CHANGELOG.md
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── get-proto
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── Object.getPrototypeOf.d.ts
│   │   │   ├── Object.getPrototypeOf.js
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── Reflect.getPrototypeOf.d.ts
│   │   │   ├── Reflect.getPrototypeOf.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── get-symbol-description
│   │   │   ├── CHANGELOG.md
│   │   │   ├── getInferredName.d.ts
│   │   │   ├── getInferredName.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── globals
│   │   │   ├── globals.json
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── globalthis
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.browser.js
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── glob-parent
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── goober
│   │   │   ├── dist
│   │   │   ├── global
│   │   │   ├── goober.d.ts
│   │   │   ├── LICENSE
│   │   │   ├── macro
│   │   │   ├── package.json
│   │   │   ├── prefixer
│   │   │   ├── README.md
│   │   │   ├── should-forward-prop
│   │   │   ├── src
│   │   │   └── typings.json
│   │   ├── gopd
│   │   │   ├── CHANGELOG.md
│   │   │   ├── gOPD.d.ts
│   │   │   ├── gOPD.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── graceful-fs
│   │   │   ├── clone.js
│   │   │   ├── graceful-fs.js
│   │   │   ├── legacy-streams.js
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   ├── polyfills.js
│   │   │   └── README.md
│   │   ├── has-bigints
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── has-flag
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── hasown
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eslint.config.mjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── tsconfig.json
│   │   ├── has-property-descriptors
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── has-proto
│   │   │   ├── accessor.d.ts
│   │   │   ├── accessor.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── mutator.d.ts
│   │   │   ├── mutator.js
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── has-symbols
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── shams.d.ts
│   │   │   ├── shams.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── has-tostringtag
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── shams.d.ts
│   │   │   ├── shams.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── hermes-estree
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── hermes-parser
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @hookform
│   │   │   └── resolvers
│   │   ├── html-encoding-sniffer
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── html-parse-stringify
│   │   │   ├── dist
│   │   │   ├── index.d.mts
│   │   │   ├── index.d.ts
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── https-proxy-agent
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @humanfs
│   │   │   ├── core
│   │   │   ├── node
│   │   │   └── types
│   │   ├── @humanwhocodes
│   │   │   ├── module-importer
│   │   │   └── retry
│   │   ├── i18next
│   │   │   ├── dist
│   │   │   ├── i18next.js
│   │   │   ├── i18next.min.js
│   │   │   ├── index.d.mts
│   │   │   ├── index.d.ts
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── typescript
│   │   ├── ignore
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── legacy.js
│   │   │   ├── LICENSE-MIT
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── import-fresh
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── imurmurhash
│   │   │   ├── imurmurhash.js
│   │   │   ├── imurmurhash.min.js
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── indent-string
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── index-to-position
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── internal-slot
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── @internationalized
│   │   │   └── number
│   │   ├── @isaacs
│   │   │   └── nonrecursive-glob-match
│   │   ├── is-alphabetical
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── is-alphanumerical
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── isarray
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── is-array-buffer
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-async-function
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-bigint
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-boolean-object
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-callable
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── is-data-view
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-date-object
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-decimal
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── is-document.all
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eslint.config.mjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── isexe
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── mode.js
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── windows.js
│   │   ├── is-extglob
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── is-finalizationregistry
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-generator-function
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-glob
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── is-map
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-negative-zero
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-number-object
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-potential-custom-element-name
│   │   │   ├── index.js
│   │   │   ├── LICENSE-MIT.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── is-regex
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-set
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-shared-array-buffer
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-string
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-symbol
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-typed-array
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-weakmap
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-weakref
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── is-weakset
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── jiti
│   │   │   ├── dist
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @jridgewell
│   │   │   ├── gen-mapping
│   │   │   ├── remapping
│   │   │   ├── resolve-uri
│   │   │   ├── sourcemap-codec
│   │   │   └── trace-mapping
│   │   ├── jsdom
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── node_modules
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── jsesc
│   │   │   ├── bin
│   │   │   ├── jsesc.js
│   │   │   ├── LICENSE-MIT.txt
│   │   │   ├── man
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── js-levenshtein
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── json5
│   │   │   ├── dist
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── json-buffer
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── json-schema-traverse
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── spec
│   │   ├── json-stable-stringify-without-jsonify
│   │   │   ├── example
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── readme.markdown
│   │   │   └── test
│   │   ├── js-tokens
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── jsx-ast-utils
│   │   │   ├── CHANGELOG.md
│   │   │   ├── elementType.js
│   │   │   ├── eventHandlersByType.js
│   │   │   ├── eventHandlers.js
│   │   │   ├── getLiteralPropValue.js
│   │   │   ├── getProp.js
│   │   │   ├── getPropValue.js
│   │   │   ├── hasAnyProp.js
│   │   │   ├── hasEveryProp.js
│   │   │   ├── hasProp.js
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   ├── propName.js
│   │   │   ├── README.md
│   │   │   ├── src
│   │   │   └── __tests__
│   │   ├── js-yaml
│   │   │   ├── bin
│   │   │   ├── dist
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── jwt-decode
│   │   │   ├── build
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── keyv
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── @kobalte
│   │   │   ├── core
│   │   │   └── utils
│   │   ├── language-subtag-registry
│   │   │   ├── data
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── language-tags
│   │   │   ├── lib
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── leaflet
│   │   │   ├── CHANGELOG.md
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── leaflet.heat
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── leaflet.markercluster
│   │   │   ├── bower.json
│   │   │   ├── build
│   │   │   ├── CHANGELOG.md
│   │   │   ├── CONTRIBUTING.md
│   │   │   ├── dist
│   │   │   ├── example
│   │   │   ├── ISSUE_TEMPLATE.md
│   │   │   ├── Jakefile.js
│   │   │   ├── MIT-LICENCE.txt
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── spec
│   │   │   └── src
│   │   ├── levn
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── lightningcss
│   │   │   ├── LICENSE
│   │   │   ├── node
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── lightningcss-linux-x64-gnu
│   │   │   ├── LICENSE
│   │   │   ├── lightningcss.linux-x64-gnu.node
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── lightningcss-linux-x64-musl
│   │   │   ├── LICENSE
│   │   │   ├── lightningcss.linux-x64-musl.node
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── locate-path
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── lodash.merge
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── lru-cache
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── lucide-react
│   │   │   ├── dist
│   │   │   ├── dynamic.d.mts
│   │   │   ├── dynamic.d.ts
│   │   │   ├── dynamicIconImports.d.mts
│   │   │   ├── dynamicIconImports.d.ts
│   │   │   ├── dynamicIconImports.mjs
│   │   │   ├── dynamic.js
│   │   │   ├── dynamic.mjs
│   │   │   ├── dynamic.mjs.map
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── lz-string
│   │   │   ├── bin
│   │   │   ├── bower.json
│   │   │   ├── libs
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── reference
│   │   │   ├── tests
│   │   │   └── typings
│   │   ├── magicast
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── magic-string
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── math-intrinsics
│   │   │   ├── abs.d.ts
│   │   │   ├── abs.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── constants
│   │   │   ├── floor.d.ts
│   │   │   ├── floor.js
│   │   │   ├── isFinite.d.ts
│   │   │   ├── isFinite.js
│   │   │   ├── isInteger.d.ts
│   │   │   ├── isInteger.js
│   │   │   ├── isNaN.d.ts
│   │   │   ├── isNaN.js
│   │   │   ├── isNegativeZero.d.ts
│   │   │   ├── isNegativeZero.js
│   │   │   ├── LICENSE
│   │   │   ├── max.d.ts
│   │   │   ├── max.js
│   │   │   ├── min.d.ts
│   │   │   ├── min.js
│   │   │   ├── mod.d.ts
│   │   │   ├── mod.js
│   │   │   ├── package.json
│   │   │   ├── pow.d.ts
│   │   │   ├── pow.js
│   │   │   ├── README.md
│   │   │   ├── round.d.ts
│   │   │   ├── round.js
│   │   │   ├── sign.d.ts
│   │   │   ├── sign.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── minimatch
│   │   │   ├── LICENSE
│   │   │   ├── minimatch.js
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── min-indent
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── ms
│   │   │   ├── index.js
│   │   │   ├── license.md
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── nanoid
│   │   │   ├── async
│   │   │   ├── bin
│   │   │   ├── index.browser.cjs
│   │   │   ├── index.browser.js
│   │   │   ├── index.cjs
│   │   │   ├── index.d.cts
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── nanoid.js
│   │   │   ├── non-secure
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── url-alphabet
│   │   ├── natural-compare
│   │   │   ├── index.js
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── next-themes
│   │   │   ├── dist
│   │   │   ├── license.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── node-releases
│   │   │   ├── data
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── object.assign
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── dist
│   │   │   ├── hasSymbols.js
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── object.fromentries
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── object-inspect
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── package-support.json
│   │   │   ├── readme.markdown
│   │   │   ├── stringWidth.js
│   │   │   ├── stringWidthRanges.js
│   │   │   └── util.inspect.js
│   │   ├── object-keys
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── isArguments.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test
│   │   ├── object.values
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── obug
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── oidc-client-ts
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── openapi-typescript
│   │   │   ├── bin
│   │   │   ├── CHANGELOG.md
│   │   │   ├── CONTRIBUTING.md
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── node_modules
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── optionator
│   │   │   ├── CHANGELOG.md
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── own-keys
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── @oxc-project
│   │   │   └── types
│   │   ├── parent-module
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── parse5
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── parse5-parser-stream
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── parse-json
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── path-exists
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── path-key
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── picocolors
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── picocolors.browser.js
│   │   │   ├── picocolors.d.ts
│   │   │   ├── picocolors.js
│   │   │   ├── README.md
│   │   │   └── types.d.ts
│   │   ├── picomatch
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── posix.js
│   │   │   └── README.md
│   │   ├── @playwright
│   │   │   └── test
│   │   ├── playwright
│   │   │   ├── cli.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── index.mjs
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── NOTICE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test.d.ts
│   │   │   ├── test.js
│   │   │   ├── test.mjs
│   │   │   ├── ThirdPartyNotices.txt
│   │   │   └── types
│   │   ├── playwright-core
│   │   │   ├── bin
│   │   │   ├── browsers.json
│   │   │   ├── cli.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── index.mjs
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── NOTICE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── ThirdPartyNotices.txt
│   │   │   └── types
│   │   ├── p-limit
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── p-locate
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── pluralize
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── pluralize.js
│   │   │   └── Readme.md
│   │   ├── possible-typed-array-names
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── postcss
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── prelude-ls
│   │   │   ├── CHANGELOG.md
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── prettier
│   │   │   ├── bin
│   │   │   ├── doc.d.ts
│   │   │   ├── doc.js
│   │   │   ├── doc.mjs
│   │   │   ├── index.cjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.mjs
│   │   │   ├── internal
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── plugins
│   │   │   ├── README.md
│   │   │   ├── standalone.d.ts
│   │   │   ├── standalone.js
│   │   │   ├── standalone.mjs
│   │   │   └── THIRD-PARTY-NOTICES.md
│   │   ├── pretty-format
│   │   │   ├── build
│   │   │   ├── LICENSE
│   │   │   ├── node_modules
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── punycode
│   │   │   ├── LICENSE-MIT.txt
│   │   │   ├── package.json
│   │   │   ├── punycode.es6.js
│   │   │   ├── punycode.js
│   │   │   └── README.md
│   │   ├── @radix-ui
│   │   │   ├── number
│   │   │   ├── primitive
│   │   │   ├── react-accessible-icon
│   │   │   ├── react-accordion
│   │   │   ├── react-alert-dialog
│   │   │   ├── react-arrow
│   │   │   ├── react-aspect-ratio
│   │   │   ├── react-avatar
│   │   │   ├── react-checkbox
│   │   │   ├── react-collapsible
│   │   │   ├── react-collection
│   │   │   ├── react-compose-refs
│   │   │   ├── react-context
│   │   │   ├── react-context-menu
│   │   │   ├── react-dialog
│   │   │   ├── react-direction
│   │   │   ├── react-dismissable-layer
│   │   │   ├── react-dropdown-menu
│   │   │   ├── react-focus-guards
│   │   │   ├── react-focus-scope
│   │   │   ├── react-form
│   │   │   ├── react-hover-card
│   │   │   ├── react-id
│   │   │   ├── react-label
│   │   │   ├── react-menu
│   │   │   ├── react-menubar
│   │   │   ├── react-navigation-menu
│   │   │   ├── react-one-time-password-field
│   │   │   ├── react-password-toggle-field
│   │   │   ├── react-popover
│   │   │   ├── react-popper
│   │   │   ├── react-portal
│   │   │   ├── react-presence
│   │   │   ├── react-primitive
│   │   │   ├── react-progress
│   │   │   ├── react-radio-group
│   │   │   ├── react-roving-focus
│   │   │   ├── react-scroll-area
│   │   │   ├── react-select
│   │   │   ├── react-separator
│   │   │   ├── react-slider
│   │   │   ├── react-slot
│   │   │   ├── react-switch
│   │   │   ├── react-tabs
│   │   │   ├── react-toast
│   │   │   ├── react-toggle
│   │   │   ├── react-toggle-group
│   │   │   ├── react-toolbar
│   │   │   ├── react-tooltip
│   │   │   ├── react-use-callback-ref
│   │   │   ├── react-use-controllable-state
│   │   │   ├── react-use-effect-event
│   │   │   ├── react-use-escape-keydown
│   │   │   ├── react-use-is-hydrated
│   │   │   ├── react-use-layout-effect
│   │   │   ├── react-use-previous
│   │   │   ├── react-use-rect
│   │   │   ├── react-use-size
│   │   │   ├── react-visually-hidden
│   │   │   └── rect
│   │   ├── radix-ui
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── react
│   │   │   ├── cjs
│   │   │   ├── compiler-runtime.js
│   │   │   ├── index.js
│   │   │   ├── jsx-dev-runtime.js
│   │   │   ├── jsx-dev-runtime.react-server.js
│   │   │   ├── jsx-runtime.js
│   │   │   ├── jsx-runtime.react-server.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── react.react-server.js
│   │   │   └── README.md
│   │   ├── react-dom
│   │   │   ├── cjs
│   │   │   ├── client.js
│   │   │   ├── client.react-server.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── profiling.js
│   │   │   ├── profiling.react-server.js
│   │   │   ├── react-dom.react-server.js
│   │   │   ├── README.md
│   │   │   ├── server.browser.js
│   │   │   ├── server.bun.js
│   │   │   ├── server.edge.js
│   │   │   ├── server.js
│   │   │   ├── server.node.js
│   │   │   ├── server.react-server.js
│   │   │   ├── static.browser.js
│   │   │   ├── static.edge.js
│   │   │   ├── static.js
│   │   │   ├── static.node.js
│   │   │   ├── static.react-server.js
│   │   │   └── test-utils.js
│   │   ├── react-hook-form
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── react-i18next
│   │   │   ├── augment-react.d.mts
│   │   │   ├── augment-react.d.ts
│   │   │   ├── augment-react.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── dist
│   │   │   ├── helpers.d.ts
│   │   │   ├── IcuTransWithoutContext.d.mts
│   │   │   ├── IcuTransWithoutContext.d.ts
│   │   │   ├── index.d.mts
│   │   │   ├── index.d.ts
│   │   │   ├── initReactI18next.d.mts
│   │   │   ├── initReactI18next.d.ts
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── react-i18next.js
│   │   │   ├── react-i18next.min.js
│   │   │   ├── README.md
│   │   │   ├── src
│   │   │   ├── TransWithoutContext.d.mts
│   │   │   └── TransWithoutContext.d.ts
│   │   ├── react-is
│   │   │   ├── build-info.json
│   │   │   ├── cjs
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── umd
│   │   ├── @react-leaflet
│   │   │   └── core
│   │   ├── react-leaflet
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── react-oidc-context
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── react-remove-scroll
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── sidecar
│   │   │   └── UI
│   │   ├── react-remove-scroll-bar
│   │   │   ├── constants
│   │   │   ├── dist
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── react-router
│   │   │   ├── CHANGELOG.md
│   │   │   ├── dist
│   │   │   ├── docs
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── react-style-singleton
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── redent
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── @redocly
│   │   │   ├── ajv
│   │   │   ├── config
│   │   │   └── openapi-core
│   │   ├── reflect.getprototypeof
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── regexp.prototype.flags
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── @remix-run
│   │   │   └── route-pattern
│   │   ├── remove-accents
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── jest.config.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── test.js
│   │   ├── require-from-string
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── resolve-from
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── @rolldown
│   │   │   ├── binding-linux-x64-gnu
│   │   │   ├── binding-linux-x64-musl
│   │   │   └── pluginutils
│   │   ├── rolldown
│   │   │   ├── bin
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── THIRD-PARTY-LICENSE
│   │   ├── safe-array-concat
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── safe-push-apply
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── safe-regex-test
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── saxes
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── saxes.d.ts
│   │   │   ├── saxes.js
│   │   │   └── saxes.js.map
│   │   ├── scheduler
│   │   │   ├── cjs
│   │   │   ├── index.js
│   │   │   ├── index.native.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── unstable_mock.js
│   │   │   └── unstable_post_task.js
│   │   ├── semver
│   │   │   ├── bin
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── range.bnf
│   │   │   ├── README.md
│   │   │   └── semver.js
│   │   ├── seroval
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── seroval-plugins
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── set-function-length
│   │   │   ├── CHANGELOG.md
│   │   │   ├── env.d.ts
│   │   │   ├── env.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── tsconfig.json
│   │   ├── set-function-name
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── tsconfig.json
│   │   ├── set-proto
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── Object.setPrototypeOf.d.ts
│   │   │   ├── Object.setPrototypeOf.js
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── Reflect.setPrototypeOf.d.ts
│   │   │   ├── Reflect.setPrototypeOf.js
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── shebang-command
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── shebang-regex
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── side-channel
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── side-channel-list
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── list.d.ts
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── side-channel-map
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── side-channel-weakmap
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── simpleheat
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── simpleheat.d.ts
│   │   │   └── simpleheat.js
│   │   ├── solid-js
│   │   │   ├── dist
│   │   │   ├── h
│   │   │   ├── html
│   │   │   ├── jsx-runtime.d.ts
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── store
│   │   │   ├── types
│   │   │   ├── universal
│   │   │   └── web
│   │   ├── solid-presence
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── solid-prevent-scroll
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── @solid-primitives
│   │   │   ├── event-listener
│   │   │   ├── keyed
│   │   │   ├── map
│   │   │   ├── media
│   │   │   ├── props
│   │   │   ├── refs
│   │   │   ├── resize-observer
│   │   │   ├── rootless
│   │   │   ├── static-store
│   │   │   ├── storage
│   │   │   ├── transition-group
│   │   │   ├── trigger
│   │   │   └── utils
│   │   ├── solid-transition-group
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── sonner
│   │   │   ├── dist
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── source-map-js
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── source-map.d.ts
│   │   │   └── source-map.js
│   │   ├── @standard-schema
│   │   │   └── utils
│   │   ├── std-env
│   │   │   ├── dist
│   │   │   ├── LICENCE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── stop-iteration-iterator
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── string.prototype.includes
│   │   │   ├── auto.js
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── tests
│   │   ├── string.prototype.trim
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── string.prototype.trimend
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── string.prototype.trimstart
│   │   │   ├── auto.js
│   │   │   ├── CHANGELOG.md
│   │   │   ├── implementation.js
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── polyfill.js
│   │   │   ├── README.md
│   │   │   ├── shim.js
│   │   │   └── test
│   │   ├── strip-indent
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── strip-json-comments
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── superjson
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── supports-color
│   │   │   ├── browser.js
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── @swc
│   │   │   └── helpers
│   │   ├── @tailwindcss
│   │   │   ├── node
│   │   │   ├── oxide
│   │   │   ├── oxide-linux-x64-gnu
│   │   │   ├── oxide-linux-x64-musl
│   │   │   ├── oxide-wasm32-wasi
│   │   │   └── vite
│   │   ├── tailwindcss
│   │   │   ├── dist
│   │   │   ├── index.css
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── preflight.css
│   │   │   ├── README.md
│   │   │   ├── theme.css
│   │   │   └── utilities.css
│   │   ├── tailwind-merge
│   │   │   ├── dist
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── @tanstack
│   │   │   ├── match-sorter-utils
│   │   │   ├── query-core
│   │   │   ├── query-devtools
│   │   │   ├── react-query
│   │   │   ├── react-query-devtools
│   │   │   ├── react-store
│   │   │   ├── react-table
│   │   │   ├── solid-virtual
│   │   │   ├── store
│   │   │   ├── table-core
│   │   │   └── virtual-core
│   │   ├── tapable
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── tapable.d.ts
│   │   ├── @testing-library
│   │   │   ├── dom
│   │   │   ├── jest-dom
│   │   │   ├── react
│   │   │   └── user-event
│   │   ├── tinybench
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── tinyexec
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── tinyglobby
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── tinyrainbow
│   │   │   ├── dist
│   │   │   ├── LICENCE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── tldts
│   │   │   ├── bin
│   │   │   ├── dist
│   │   │   ├── index.ts
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── tldts-core
│   │   │   ├── dist
│   │   │   ├── index.ts
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── src
│   │   ├── tough-cookie
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── tr46
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── ts-api-utils
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── tslib
│   │   │   ├── CopyrightNotice.txt
│   │   │   ├── LICENSE.txt
│   │   │   ├── modules
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── SECURITY.md
│   │   │   ├── tslib.d.ts
│   │   │   ├── tslib.es6.html
│   │   │   ├── tslib.es6.js
│   │   │   ├── tslib.es6.mjs
│   │   │   ├── tslib.html
│   │   │   └── tslib.js
│   │   ├── tw-animate-css
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── type-check
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── typed-array-buffer
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── typed-array-byte-length
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── typed-array-byte-offset
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eslint.config.mjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── typed-array-length
│   │   │   ├── CHANGELOG.md
│   │   │   ├── eslint.config.mjs
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── type-fest
│   │   │   ├── index.d.ts
│   │   │   ├── license-cc0
│   │   │   ├── license-mit
│   │   │   ├── package.json
│   │   │   ├── readme.md
│   │   │   └── source
│   │   ├── @types
│   │   │   ├── aria-query
│   │   │   ├── chai
│   │   │   ├── deep-eql
│   │   │   ├── estree
│   │   │   ├── geojson
│   │   │   ├── json-schema
│   │   │   ├── leaflet
│   │   │   ├── leaflet.heat
│   │   │   ├── leaflet.markercluster
│   │   │   ├── node
│   │   │   ├── react
│   │   │   └── react-dom
│   │   ├── typescript
│   │   │   ├── bin
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── SECURITY.md
│   │   │   └── ThirdPartyNoticeText.txt
│   │   ├── @typescript-eslint
│   │   │   ├── eslint-plugin
│   │   │   ├── parser
│   │   │   ├── project-service
│   │   │   ├── scope-manager
│   │   │   ├── tsconfig-utils
│   │   │   ├── types
│   │   │   ├── typescript-estree
│   │   │   ├── type-utils
│   │   │   ├── utils
│   │   │   └── visitor-keys
│   │   ├── typescript-eslint
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── unbox-primitive
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── undici
│   │   │   ├── docs
│   │   │   ├── index.d.ts
│   │   │   ├── index-fetch.js
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── scripts
│   │   │   └── types
│   │   ├── undici-types
│   │   │   ├── agent.d.ts
│   │   │   ├── api.d.ts
│   │   │   ├── balanced-pool.d.ts
│   │   │   ├── cache.d.ts
│   │   │   ├── client.d.ts
│   │   │   ├── connector.d.ts
│   │   │   ├── content-type.d.ts
│   │   │   ├── cookies.d.ts
│   │   │   ├── diagnostics-channel.d.ts
│   │   │   ├── dispatcher.d.ts
│   │   │   ├── env-http-proxy-agent.d.ts
│   │   │   ├── errors.d.ts
│   │   │   ├── eventsource.d.ts
│   │   │   ├── fetch.d.ts
│   │   │   ├── file.d.ts
│   │   │   ├── filereader.d.ts
│   │   │   ├── formdata.d.ts
│   │   │   ├── global-dispatcher.d.ts
│   │   │   ├── global-origin.d.ts
│   │   │   ├── handlers.d.ts
│   │   │   ├── header.d.ts
│   │   │   ├── index.d.ts
│   │   │   ├── interceptors.d.ts
│   │   │   ├── LICENSE
│   │   │   ├── mock-agent.d.ts
│   │   │   ├── mock-client.d.ts
│   │   │   ├── mock-errors.d.ts
│   │   │   ├── mock-interceptor.d.ts
│   │   │   ├── mock-pool.d.ts
│   │   │   ├── package.json
│   │   │   ├── patch.d.ts
│   │   │   ├── pool.d.ts
│   │   │   ├── pool-stats.d.ts
│   │   │   ├── proxy-agent.d.ts
│   │   │   ├── readable.d.ts
│   │   │   ├── README.md
│   │   │   ├── retry-agent.d.ts
│   │   │   ├── retry-handler.d.ts
│   │   │   ├── util.d.ts
│   │   │   ├── webidl.d.ts
│   │   │   └── websocket.d.ts
│   │   ├── update-browserslist-db
│   │   │   ├── check-npm-version.js
│   │   │   ├── cli.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── utils.js
│   │   ├── uri-js
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── yarn.lock
│   │   ├── uri-js-replace
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── use-callback-ref
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── use-sidecar
│   │   │   ├── dist
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── use-sync-external-store
│   │   │   ├── cjs
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── shim
│   │   │   └── with-selector.js
│   │   ├── vite
│   │   │   ├── bin
│   │   │   ├── client.d.ts
│   │   │   ├── dist
│   │   │   ├── LICENSE.md
│   │   │   ├── misc
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── types
│   │   ├── @vitejs
│   │   │   └── plugin-react
│   │   ├── @vitest
│   │   │   ├── coverage-v8
│   │   │   ├── istanbul-lib-coverage
│   │   │   ├── istanbul-lib-report
│   │   │   ├── mocker
│   │   │   └── spy
│   │   ├── vitest
│   │   │   ├── browser
│   │   │   ├── config.d.ts
│   │   │   ├── coverage.d.ts
│   │   │   ├── dist
│   │   │   ├── environments.d.ts
│   │   │   ├── globals.d.ts
│   │   │   ├── import-meta.d.ts
│   │   │   ├── importMeta.d.ts
│   │   │   ├── index.cjs
│   │   │   ├── index.d.cts
│   │   │   ├── jsdom.d.ts
│   │   │   ├── LICENSE.md
│   │   │   ├── mocker.d.ts
│   │   │   ├── node.d.ts
│   │   │   ├── optional-runtime-types.d.ts
│   │   │   ├── optional-types.d.ts
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── reporters.d.ts
│   │   │   ├── runners.d.ts
│   │   │   ├── snapshot.d.ts
│   │   │   ├── suite.d.ts
│   │   │   ├── suppress-warnings.cjs
│   │   │   ├── vitest.mjs
│   │   │   └── worker.d.ts
│   │   ├── w3c-xmlserializer
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── webidl-conversions
│   │   │   ├── lib
│   │   │   ├── LICENSE.md
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── whatwg-mimetype
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── whatwg-url
│   │   │   ├── index.js
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── webidl2js-wrapper.js
│   │   ├── which
│   │   │   ├── bin
│   │   │   ├── CHANGELOG.md
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── which.js
│   │   ├── which-boxed-primitive
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── which-builtin-type
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── which-collection
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── test
│   │   │   └── tsconfig.json
│   │   ├── which-typed-array
│   │   │   ├── CHANGELOG.md
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── tsconfig.json
│   │   ├── why-is-node-running
│   │   │   ├── cli.js
│   │   │   ├── include.js
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── word-wrap
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── xmlchars
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── xml
│   │   │   ├── xmlchars.d.ts
│   │   │   ├── xmlchars.js
│   │   │   ├── xmlchars.js.map
│   │   │   └── xmlns
│   │   ├── xml-name-validator
│   │   │   ├── lib
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── yallist
│   │   │   ├── iterator.js
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   └── yallist.js
│   │   ├── yaml-ast-parser
│   │   │   ├── dist
│   │   │   ├── license.txt
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── src
│   │   │   ├── test
│   │   │   ├── tsconfig.json
│   │   │   └── workspace.json
│   │   ├── yargs-parser
│   │   │   ├── browser.js
│   │   │   ├── build
│   │   │   ├── CHANGELOG.md
│   │   │   ├── LICENSE.txt
│   │   │   ├── package.json
│   │   │   └── README.md
│   │   ├── yocto-queue
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── license
│   │   │   ├── package.json
│   │   │   └── readme.md
│   │   ├── zod
│   │   │   ├── compile.cjs
│   │   │   ├── compile.d.cts
│   │   │   ├── compile.d.ts
│   │   │   ├── compile.js
│   │   │   ├── index.cjs
│   │   │   ├── index.d.cts
│   │   │   ├── index.d.ts
│   │   │   ├── index.js
│   │   │   ├── LICENSE
│   │   │   ├── locales
│   │   │   ├── mini
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── src
│   │   │   ├── v3
│   │   │   ├── v4
│   │   │   └── v4-mini
│   │   ├── zod-validation-error
│   │   │   ├── LICENSE
│   │   │   ├── package.json
│   │   │   ├── README.md
│   │   │   ├── README.v3.md
│   │   │   ├── v3
│   │   │   └── v4
│   │   └── zrender
│   │       ├── build
│   │       ├── dist
│   │       ├── index.d.ts
│   │       ├── index.js
│   │       ├── index.ts
│   │       ├── lib
│   │       ├── LICENSE
│   │       ├── node_modules
│   │       ├── package.json
│   │       ├── package.README.md
│   │       ├── README.md
│   │       └── src
│   ├── officer
│   │   └── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── playwright.config.ts
│   ├── public
│   ├── src
│   │   ├── apps
│   │   │   ├── citizen
│   │   │   ├── field
│   │   │   └── officer
│   │   ├── assets
│   │   │   ├── dscc-logo.png
│   │   │   └── police-logo.webp
│   │   ├── features
│   │   │   ├── appeals
│   │   │   ├── applications
│   │   │   ├── appointments
│   │   │   ├── approvals
│   │   │   ├── audit
│   │   │   ├── chassis
│   │   │   ├── checklists
│   │   │   ├── citizen
│   │   │   ├── committees
│   │   │   ├── dashboard
│   │   │   ├── drivers
│   │   │   ├── driving
│   │   │   ├── enforcement
│   │   │   ├── files
│   │   │   ├── finance
│   │   │   ├── fitness
│   │   │   ├── garage
│   │   │   ├── garages
│   │   │   ├── geo
│   │   │   ├── iam
│   │   │   ├── licenceApps
│   │   │   ├── licences
│   │   │   ├── manufacturer
│   │   │   ├── manufacturing
│   │   │   ├── map
│   │   │   ├── modules
│   │   │   ├── notify
│   │   │   ├── offices
│   │   │   ├── owners
│   │   │   ├── person
│   │   │   ├── police
│   │   │   ├── profiles
│   │   │   ├── qr
│   │   │   ├── registration
│   │   │   ├── reports
│   │   │   ├── roles
│   │   │   ├── settings
│   │   │   ├── staffProfile
│   │   │   ├── users
│   │   │   └── vehicles
│   │   ├── locales
│   │   │   ├── bn
│   │   │   └── en
│   │   ├── shared
│   │   │   ├── actAs
│   │   │   ├── api
│   │   │   ├── AppProviders.tsx
│   │   │   ├── auth
│   │   │   ├── charts
│   │   │   ├── city
│   │   │   ├── components
│   │   │   ├── ErrorBoundary.tsx
│   │   │   ├── files
│   │   │   ├── i18n
│   │   │   ├── layout
│   │   │   ├── map
│   │   │   ├── mountApp.tsx
│   │   │   ├── pages
│   │   │   ├── theme
│   │   │   ├── useBackendStatus.ts
│   │   │   └── utils
│   │   ├── test
│   │   │   ├── setup.ts
│   │   │   └── utils.tsx
│   │   └── vite-env.d.ts
│   ├── test-results
│   ├── tsconfig.app.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   └── vitest.config.ts
├── homepage
│   ├── assets
│   │   ├── favicon.svg
│   │   ├── fonts
│   │   │   ├── NotoSansBengali-Bold.woff2
│   │   │   └── NotoSansBengali-Regular.woff2
│   │   └── notices
│   │       └── README.md
│   ├── config.template.js
│   ├── content
│   │   ├── bn.json
│   │   ├── contact.json
│   │   ├── en.json
│   │   ├── faq.json
│   │   ├── fees.json
│   │   ├── notices.json
│   │   └── services.json
│   ├── css
│   │   └── site.css
│   ├── index.html
│   ├── js
│   │   └── site.js
│   └── pages
│       ├── 404.html
│       ├── address.html
│       ├── contact.html
│       ├── faq.html
│       ├── fees.html
│       ├── notices.html
│       ├── services.html
│       └── signin.html
├── infra
│   ├── keycloak
│   │   ├── configure.sh
│   │   ├── Dockerfile
│   │   ├── providers
│   │   ├── realm
│   │   │   └── realm-dscc.json
│   │   └── themes
│   │       └── dscc
│   ├── minio
│   │   ├── Dockerfile
│   │   └── init-buckets.sh
│   ├── monitoring
│   ├── nginx
│   │   ├── 10-homepage-config.sh
│   │   ├── 25-selfsigned-cert.sh
│   │   ├── dev_common.conf
│   │   ├── dev.conf.template
│   │   ├── homepage_headers.conf
│   │   ├── nginx.conf
│   │   ├── nginx.prod.common.inc.template
│   │   ├── nginx.prod.conf.template
│   │   ├── placeholder
│   │   │   └── index.html
│   │   ├── prefix-proxy.conf
│   │   ├── proxy_params.conf
│   │   ├── proxy_params_ws.conf
│   │   └── test.sh
│   ├── postgres
│   │   └── init
│   │       ├── 01-extensions.sql
│   │       └── 02-nidmock.sh
│   └── scripts
│       ├── full-speed.sh
│       ├── gen-secrets.sh
│       ├── lib-env.sh
│       ├── mail-test.sh
│       ├── package.sh
│       ├── parallel-lint.sh
│       ├── pre-commit-frontend.sh
│       ├── pre-commit-homepage.sh
│       ├── preflight-ports.sh
│       ├── smoke-p0.1.sh
│       ├── smoke-p0.2.sh
│       ├── smoke-p0.3.sh
│       ├── smoke-p0.4.sh
│       ├── smoke-prod.sh
│       └── wait-healthy.sh
├── Makefile
├── MANUALS.md
├── mobileapp
│   ├── ABOUT.md
│   ├── AGENTS.md
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── CHANGELOG.md
│   ├── DATABASE.md
│   ├── DECISIONS.md
│   ├── docs
│   │   ├── audits
│   │   └── prompts
│   │       ├── M0.1-tools-and-empty-app.md
│   │       ├── M0.2-theme-languages-shell.md
│   │       ├── M0.3-backend-mobile-api.md
│   │       ├── M1.1-officer-login.md
│   │       ├── M1.2-scan-qr.md
│   │       ├── M1.3-profile-screens.md
│   │       ├── M2.1-file-case-fine.md
│   │       ├── M2.2-cases-list-detail.md
│   │       ├── M3.1-search.md
│   │       ├── M3.2-home-and-settings.md
│   │       ├── M4.1-demo-release.md
│   │       └── M_README.md
│   ├── INDEX_FILE.md
│   ├── INSTRUCTIONS.md
│   ├── README.md
│   ├── STATUS.md
│   ├── STRUCTURE.md
│   ├── TESTING.md
│   ├── TODO.md
│   └── UI_GUIDE.md
├── NEW_DEPLOY.md
├── nidmock
│   ├── config
│   │   ├── __init__.py
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── Dockerfile
│   ├── hub
│   │   ├── admin.py
│   │   ├── apps.py
│   │   ├── __init__.py
│   │   ├── management
│   │   │   ├── commands
│   │   │   └── __init__.py
│   │   ├── migrations
│   │   │   ├── 0001_initial.py
│   │   │   └── __init__.py
│   │   ├── models.py
│   │   ├── templates
│   │   │   └── admin
│   │   ├── tests.py
│   │   ├── urls.py
│   │   └── views.py
│   ├── manage.py
│   ├── README.md
│   ├── records
│   │   ├── admin.py
│   │   ├── apps.py
│   │   ├── importing.py
│   │   ├── __init__.py
│   │   ├── management
│   │   │   ├── commands
│   │   │   └── __init__.py
│   │   ├── matching.py
│   │   ├── migrations
│   │   │   ├── 0001_initial.py
│   │   │   └── __init__.py
│   │   ├── models.py
│   │   ├── portal.py
│   │   ├── templates
│   │   │   ├── admin
│   │   │   └── records
│   │   ├── tests.py
│   │   ├── urls.py
│   │   └── views.py
│   └── requirements.txt
├── README.md
├── README_MOBILE.md
├── README_R7.md
├── README_W.md
├── README_X.md
├── REVISION_PACK_README.md
├── REVISION_W.md
├── scripts
│   └── check_homepage_links.py
├── STATUS.md
├── test-results
└── TODO.md

1265 directories, 3578 files
