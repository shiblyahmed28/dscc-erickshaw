# X10.6 — rehearsal of the VM deployment (2026-12-09)

The AI never logged in to the VM. Everything below ran on the development laptop.

## What was set up

`make up-rehearsal` (`scripts/vm/rehearse.sh`): the production Compose file, built with the prefix
`/erickshaw`, as project `dscc-rehearsal`, behind a front nginx **1.18** (the VM's version) that
includes the shipped `infra/vm/nginx-spectrumbd.conf` on the made-up domain `spectrumbd.test` with a
self-signed certificate. Mail went to the test catcher; SMS, payment and NID were mocks.

## Results

| Check | Result |
| --- | --- |
| build and start from an empty server; one-shot services end with 0 | pass, after the fixes below |
| `make e2e-prefix` (6 browser checks) | pass: homepage and sign-in page links; the root site untouched, no HSTS, `/auth/admin/` 403, `/admin/` 404; QR redirect; citizen sign-in and a signed PDF download; officer password + authenticator and a deep link; a password mail whose link carries the prefix |
| demo data (`demo-seed`), and a second run | pass; the second run made nothing |
| mock NID portal: records loaded, the backend's check answers `VERIFIED` | pass |
| `backup.sh`, then `restore.sh`, then `make e2e-prefix` again | pass: a table and a file added after the backup were gone, counts unchanged |
| release zip (`make package`), unzipped, `docker compose build` | pass (14 MB; before the fix it was 530 MB) |
| `systemd-analyze verify` on the unit file | no finding (the unit was not installed) |

## What the rehearsal found (all fixed)

| Found | Effect on a real server |
| --- | --- |
| the web image did not build (`homepage/` excluded) | no installation at all |
| `PUBLIC_BASE_URL` never reached the backend | every QR code, mail link and PDF link pointed at `localhost` |
| payment gateway and key rotation settings were not passed on | real payments could not be configured |
| signed file links lost the `/erickshaw` path | downloads failed |
| one trusted proxy assumed | all visitors shared one rate limit |
| homepage addresses doubled the prefix | broken homepage buttons |
| Keycloak always required STARTTLS | no mail with a server that has none (the test catcher) |
| the seed stopped on a password Keycloak had seen before | the second start failed |
| the NID check had no service | the mock was added (ADR-X99), off unless asked for |
| the release zip packed `.venv` and `.tools` | 530 MB uploads |

Found by reading `NEW_DEPLOY.md`: an earlier demo runs on the VM as project `dscc-prod`, which is
also the Compose file's default name, on ports the first draft of the guide used. The guide now
sets `COMPOSE_PROJECT_NAME=dscc-erickshaw`, ports 8091/8454, and checks the name before the first start.

## Not rehearsed, and why

| Guide step | Why |
| --- | --- |
| 1, 2: SSH, updates, Docker install, `daemon.json`, swap, firewall, the port and mail checks | needs the VM |
| 3: copying the file into the VM's own nginx and reloading it | needs the VM; the file itself was tested |
| 4: the GitHub deploy key and clone | needs the VM and the repository settings |
| 6: the real certificate | only checked from outside (valid until 2027-06-24) |
| 7: installing the systemd unit, a reboot, `createsuperuser` | needs the VM; interactive |
| 8: the Keycloak admin console | the shipped file closes it |
| 11: real SMS | needs the gateway key (X10.7) |
| 12: citizen sign-up with a one-time code, a document upload, a phone scanning a plate | not in the browser checks: do them by hand |
| 13: cron, copying backups off the server | needs the VM |
| 14: upgrading to a newer tag | there is no newer tag yet |
| Apache variant | the VM runs nginx |
