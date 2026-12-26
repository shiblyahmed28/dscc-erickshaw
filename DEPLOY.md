# DEPLOY.md — deploying the system

## The server in use: `https://spectrumbd.net/erickshaw/` (VM 36.255.69.12)

Deployed on 2026-12-09 as a **demonstration** (invented records, mock payment and NID). It ran for a few hours by IP and ports, then moved to the domain the same day.

| | |
| --- | --- |
| VM | public `36.255.69.12`, private `192.168.10.48`; Ubuntu 22.04, 8 CPU, 31 GB |
| SSH | `ssh -J root@36.255.69.114 root@192.168.10.48` |
| Folder, Docker project | `/opt/dscc`, `dscc-erickshaw` (volumes `dscc-prod_*` of an earlier demo are left alone) |
| Settings | `/opt/dscc/.env.prod` (mode 600; keep a copy off the server). The IP-address settings are kept in `.env.prod.ip-addresses` |
| Front web server | the VM's nginx: one line `include /etc/nginx/snippets/dscc-erickshaw.conf;` in the 443 block of `/etc/nginx/sites-available/spectrumbd.net`. **If that file is ever rewritten, add the line again** |

| Address | What |
| --- | --- |
| `https://spectrumbd.net/erickshaw/` | homepage |
| `…/erickshaw/citizen/` · `…/erickshaw/officer/` | citizen and officer portals |
| `http://36.255.69.12:8030/` | mock NID portal (plain HTTP, its own login) |
| `https://spectrumbd.net/` | the earlier static site, unchanged |

**Inbound ports:** 80, 443 and 8030. 8080, 8443, 8090 and 8453 listen on the server only. **Outbound:** 587 (Gmail), 443. The VM cannot reach its own public address: test on the server with `curl --resolve spectrumbd.net:443:127.0.0.1`. The Keycloak admin console is closed (403) in the nginx snippet; to open it, follow step 8 of the guide.

All commands below run on the VM in `/opt/dscc`, with `D="docker compose --env-file .env.prod -f docker-compose.prod.yml"`.

### A first install again

```bash
# on your computer
make package VERSION=1.0.1
scp -J root@36.255.69.114 dist-release/dscc-erickshaw-1.0.1.zip root@192.168.10.48:/opt/dscc/
# on the VM
cd /opt/dscc && unzip -o dscc-erickshaw-1.0.1.zip
scripts/vm/make-env.sh 36.255.69.12          # fresh secrets, IP-address settings; refuses to overwrite
```

Then set the domain lines in `.env.prod`:

```bash
PUBLIC_BASE_URL=https://spectrumbd.net/erickshaw
PUBLIC_BASE_PATH=/erickshaw
CITIZEN_BASE_URL=
OFFICER_BASE_URL=
BIND_HOST=127.0.0.1
TRUSTED_PROXY_COUNT=2
DJANGO_ALLOWED_HOSTS=spectrumbd.net,backend,localhost,127.0.0.1
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_CSRF_TRUSTED_ORIGINS=https://spectrumbd.net
DJANGO_CORS_ALLOWED_ORIGINS=https://spectrumbd.net
```

```bash
$D up -d --build
$D exec nidmock python manage.py seed_records
$D exec nidmock python manage.py createsuperuser           # the mock portal's login
mkdir -p backups && chown 1000 backups
$D --profile demo run --rm demo-seed                       # the X10.4 demo data, 15 to 20 minutes
cp infra/vm/nginx-spectrumbd.conf /etc/nginx/snippets/dscc-erickshaw.conf   # then the include line, nginx -t, reload
```

Logins are listed in `/opt/dscc/backups/demo-sheet.md`; their passwords are the `*_PASSWORD` lines of `.env.prod`.

### Mail and SMS keys

`scripts/vm/set-keys.sh` (hidden input), or edit `.env.prod` and run `$D up -d`. Never change the database, MinIO, Keycloak, Django or `PII_*` secrets of a running install. Test SMS: `$D exec backend python manage.py sms_test 01XXXXXXXXX`. Invented demo numbers are never texted while `ALLOW_DEMO_SEED=true`. Preflight (sends nothing, never prints the key): `$D exec backend python manage.py sms_preflight`. The eight live checks: [`docs/SMS_TEST_CHECKLIST.md`](docs/SMS_TEST_CHECKLIST.md).

### A new version

```bash
scripts/vm/backup.sh
unzip -o <new zip>          # .env.prod is not in the zip and stays
$D up -d --build
$D exec backend python manage.py seed_roles --add-missing   # existing roles get the new pages
```

**Background and troubleshooting:** [`docs/DEPLOY_VM_GUIDE.md`](docs/DEPLOY_VM_GUIDE.md).

---

# Reference: the earlier single-address install on 36.255.69.107 (zip → scp → unzip → docker compose)

The complete system (database, Keycloak login, file store, API, background workers, the web apps — citizen, officer and field — and the web server) runs from **one file**, `docker-compose.prod.yml`, with **one command**. Nothing needs to be installed on the VM except Docker and `unzip`.

This guide is written for one concrete target:

| | |
| --- | --- |
| VM | `36.255.69.107` |
| SSH port | **2222** (not 22) |
| Copy method | `scp` (note: `scp` takes **`-P`** capital, `ssh` takes **`-p`** lowercase) |
| Address people use | **`https://36.255.69.107`** (port 443, self-signed certificate; port 80 only redirects) |
| Settings | the defaults of `.env.prod.example`: `PUBLIC_PORT=80`, `PUBLIC_HTTPS_PORT=443`, `BIND_HOST=0.0.0.0`; TLS with a self-signed certificate made by the web container |

The login is `spector` (member of the `docker` group) and the SSH key is `~/.ssh/cbrm`; the project lives in `/opt/dscc`. One-time, as an admin on the VM: `sudo chown spector:spector /opt/dscc`.

> **Another copy already runs on the VM?** Do not follow §§3–7 as written: use **§11** (a second deployment on shifted ports, its own folder, project name and volumes). It leaves the existing system untouched.

> **Which file for what.** `docker-compose.yml` is the *development* stack (source mounted, dev servers, test tools). **`docker-compose.prod.yml` is the deployment.** Never mix them on one machine.

## 0. What you need

| | |
| --- | --- |
| VM | Linux (Ubuntu 22.04/24.04 or similar), 4 CPU, 8 GB RAM, 40 GB free disk, outbound internet for the first build |
| Network | Inbound **TCP 2222** (SSH) and **TCP 443** (the system) and **TCP 80** (redirects to HTTPS) open in the VM firewall / cloud security group. Nothing else needs to be open |
| On the VM | Docker Engine 26+ with the Compose plugin (`docker compose version`), `unzip`, a login that can run `docker`. **Ports 80 and 443 must be free** (stop Apache/nginx if installed) |
| On your computer | `zip` or `make`, `ssh`, `scp`, and this project folder |
| Time | The first build takes **about 20–25 minutes** (MinIO is built from source). Later builds reuse the cache and take a few minutes |

Optional but convenient: put the VM in `~/.ssh/config` on your computer so you can type `ssh dscc-vm` and `scp … dscc-vm:`:
```
Host dscc-vm
    HostName 36.255.69.107
    Port 2222
    User spector
    IdentityFile ~/.ssh/cbrm
```
The rest of this guide uses the full commands so it works without that.

First check you can reach the VM:
```bash
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107 'docker compose version && port=$(ss -ltn "sport = :80" | tail -n +2 | wc -l); echo "listeners on port 80: $port"'
```
`listeners on port 80: 0` is what you want. If Docker is missing, install it once on the VM:
```bash
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"      # log out and in again
sudo apt-get install -y unzip
exit
```

**A user of its own (recommended on a new server).** So that nobody works as `root`, make one user for the system, who owns the folder. Members of the `docker` group can control the whole machine: add nobody else to it.
```bash
sudo adduser --disabled-password --gecos "" dscc
sudo usermod -aG docker dscc
sudo install -d -o dscc -g dscc -m 750 /opt/dscc
sudo -iu dscc                         # then follow the guide from section 3
```
The boot unit (`infra/vm/dscc-erickshaw.service`) runs from `/opt/dscc`; add `User=dscc` under `[Service]` to run it as this user.

## 1. Make the zip (on your computer)

```bash
cd dscc-erickshaw
make package VERSION=1.0.1             # or: infra/scripts/package.sh 1.0.1
```
This writes `dist-release/dscc-erickshaw-1.0.1.zip` (about 7 MB) and prints its SHA-256. The archive holds everything the stack needs and **never** includes `.git`, `node_modules`, `.env` files, backups or build output. Use whatever version number you like; the examples below use `1.0.1`.

Without `make`, the equivalent is:
```bash
mkdir -p dist-release
zip -r dist-release/dscc-erickshaw-1.0.1.zip . \
  -x '.git/*' '.env' '.env.*' '*/.env*' 'admin_credentials.md' 'secrets/*' '.claude*' '*/.venv/*' '.venv/*' '.tools/*' \
     '*/node_modules/*' 'frontend/dist/*' 'mobileapp/*' 'dist/*' 'backups/*' '*/__pycache__/*' 'dist-release/*' '*.zip'
unzip -l dist-release/dscc-erickshaw-1.0.1.zip | grep -i 'credential\|/\.env$' && echo 'STOP: secrets in the archive'
zip dist-release/dscc-erickshaw-1.0.1.zip .env.prod.example
sha256sum dist-release/dscc-erickshaw-1.0.1.zip
```

## 2. Copy it to the VM with scp (port 2222)

```bash
scp -i ~/.ssh/cbrm -P 2222 dist-release/dscc-erickshaw-1.0.1.zip spector@36.255.69.107:/opt/dscc/
```
- Key file: `scp -i ~/.ssh/cbrm -P 2222 …`.
- Check the file arrived intact: run `sha256sum dscc-erickshaw-1.0.1.zip` on the VM and compare with the value printed in step 1.

## 3. Unzip on the VM

```bash
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107
cd /opt/dscc
unzip -o dscc-erickshaw-1.0.1.zip
ls                                      # docker-compose.prod.yml  .env.prod.example  backend/  frontend/  infra/ …
```
For an upgrade, unzip into the **same** folder: the data lives in Docker volumes, not in this folder (§7). Your `.env.prod` is not in the zip, so it is kept.

## 4. Configure (`.env.prod`, on the VM)

```bash
cd /opt/dscc
cp .env.prod.example .env.prod
chmod 600 .env.prod
infra/scripts/gen-secrets.sh            # prints fresh random secrets
nano .env.prod                          # paste them in, then set the values below
```

The address block must be exactly this for the VM (these are also the defaults of the template, except the IP):
```
PUBLIC_BASE_URL=https://36.255.69.107
PUBLIC_PORT=80
BIND_HOST=0.0.0.0
DJANGO_ALLOWED_HOSTS=36.255.69.107,localhost,127.0.0.1,backend
DJANGO_CSRF_TRUSTED_ORIGINS=https://36.255.69.107
DJANGO_CORS_ALLOWED_ORIGINS=https://36.255.69.107
DJANGO_SECURE_SSL_REDIRECT=false
DJANGO_SECURE_COOKIES=true
```
`PUBLIC_BASE_URL` must be the address typed in the browser **exactly** (`https://` + IP, no trailing slash, no port). Keycloak's redirect addresses and the file download links are built from it. Opening the system through any other name (e.g. a domain) needs that name set here and a redeploy (§5).

**Every other value you must set:**

| Variable | What to put |
| --- | --- |
| `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD` | The first administrator and a temporary password of 12+ characters |
| `SEED_ADMIN_EMAILS` | Optional. Comma-separated emails that are created as DSCC administrators on every `docker compose up` (role `dscc_admin`, every DSCC permission, all zones, plus the DSCC work roles). Leave it unset to get `shiblyahmed28@gmail.com` and `sis.sumon@gmail.com`; set it empty (`SEED_ADMIN_EMAILS=`) for none. No password is needed here (see §6) |
| `SUPER_ADMIN_EMAIL` (default `admin@dscc.local`), `SUPER_ADMIN_PASSWORD`, `SUPER_ADMIN_NAME` | Optional (W1.1). The **super administrator** holds every permission of every organisation (DSCC, police, manufacturers) and is repaired after every migrate and start. Give it a password of 12+ characters only if you want to sign in as it (temporary, ADR-X97); leave the password empty to create no login. Change the default address to a real mailbox in production |
| `SMS_PROVIDER` | `mock` (default): **no text message is really sent**; every SMS is stored on the officer page *Dev → SMS outbox*. `cloudxino`: the **real** gateway (sms.cloudxino.com, ADR-X121); then the key and the secret below are **required** and the app refuses to start without them |
| `SMS_ALLOW_MOCK` (`false`) | Production refuses to start with `SMS_PROVIDER=mock` (no text is sent and codes sit in a table); set `true` only for a demo install. `SMS_API_URL` must be `https://` (XR-4) |
| `SMS_API_KEY`, `SMS_API_SECRET` | The **API key** and the **API secret** from the CloudXino portal. Written **only** in `.env.prod` (`chmod 600`): never in the code, the docs or a command line. They are sent in headers, so they never appear in a URL, a log or an access log |
| `SMS_API_URL` | `https://sms.cloudxino.com/api/v1/sms/send` (also the default). Only an `https://` address of `cloudxino.com` is accepted |
| `SMS_SENDER_ID` | Empty: the account's default sender id. Set it only to use another sender id that CloudXino has **approved** for the account; any other is refused |
| `SMS_LOW_CREDIT_ALERT_EMAIL` | The mailbox that is told when the gateway refuses our messages (a wrong key, or no credit left). **At most one alert an hour.** Set it to a real mailbox, or nobody is told |
| `SMS_ONLY_TO` | Only for a live test: mobile numbers (comma separated); when set, no other number is texted. **Empty on a system in use** |
| `SMS_MAX_CHARS`, `SMS_PHONE_FORMAT`, `SMS_SENDER_PREFIX`, `SMS_RETRY_MAX`, `SMS_TIMEOUT_SECONDS` | Optional. The text limit (default 60 characters), the number format (`LOCAL` = `01XXXXXXXXX`, `E164` = `8801XXXXXXXXX`), the sender prefix (`DSCC`), how many times a failed message is tried again (3) and the gateway timeout (10 s) |
| `TAG_KEYS_HOST_FILE`, `TAG_KEYS_FILE`, `TAG_SIMULATOR_ENABLED`, `TAG_ALLOW_SIMULATOR` | Smart plates and chips (X13). `TAG_KEYS_HOST_FILE` is the key file on the server (`chown 1000`, `chmod 0400`; Compose mounts it read-only at `/run/secrets/tag-keys.json`), and `TAG_KEYS_FILE=/run/secrets/tag-keys.json` tells the backend to read it; leave both empty without real chips. It is the secrets file that holds the chip master keys (key ids, never in the database or the repository; mode `0400`, readable only by the backend container; the key ceremony is in `docs/SECURITY.md`). `TAG_SIMULATOR_ENABLED` turns on the tag and reader simulators (`false` on a system in use); production **refuses to start** with it on unless `TAG_ALLOW_SIMULATOR=true`, which is for the demonstration VM only |
| `OTP_TTL_MINUTES`, `OTP_LENGTH`, `OTP_MAX_ATTEMPTS`, `OTP_RESEND_SECONDS`, `OTP_MAX_PER_HOUR`, `OTP_MAX_SMS_PER_PHONE_PER_HOUR` | Optional. The one-time code's own rules: it lives ten minutes, is six digits, may be tried five times, may be asked for again after a minute, and at most five codes go to one phone (or one contact) in an hour |
| `CITIZEN_BASE_URL`, `OFFICER_BASE_URL`, `OFFICER_PORT`, `OFFICER_HTTPS_PORT` | Optional (W1.3). Leave the two URLs empty for **one address** (default). For the citizen and officer portals on two addresses set both, open `OFFICER_PORT` (default 8090) and `OFFICER_HTTPS_PORT` (8453) in the firewall, and add both addresses to `DJANGO_CSRF_TRUSTED_ORIGINS` and `DJANGO_CORS_ALLOWED_ORIGINS` (see the comments in `.env.prod.example`) |
| `POSTGRES_PASSWORD`, `KC_DB_PASSWORD`, `KC_BOOTSTRAP_ADMIN_PASSWORD`, `KEYCLOAK_ADMIN_CLIENT_SECRET`, `MINIO_ROOT_PASSWORD`, `S3_SECRET_KEY`, `DJANGO_SECRET_KEY` | From `gen-secrets.sh` |
| `PII_ENCRYPTION_KEY`, `PII_HASH_PEPPER` | From `gen-secrets.sh`. **Back them up now** (§7): losing them makes stored NIDs unreadable (`QR_SIGNING_PRIVATE_KEY` was retired in W0.2: remove it from `.env.prod`; QR codes hold only a random token) |
| `EMAIL_MODE=gmail`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | The sending Gmail/Workspace account and its **app password** (login codes for citizens are emailed). `mailpit` is refused in production |
| `PAYMENT_MODE` (`live` by default), `PAYMENT_ALLOW_MOCK` | The built-in **mock** payment gateway lets anyone mark an invoice paid, so production refuses to start with `PAYMENT_MODE=mock`. For a **demo** install without real payment channels set both `PAYMENT_MODE=mock` and `PAYMENT_ALLOW_MOCK=true`. Real channels need their `PAYMENT_<CHANNEL>_*` credentials and the go-live checklist in `docs/integrations/PAYMENTS.md` |
| `VITE_MAP_TILE_URL` | Map tiles. The default is OpenStreetMap's public server (light use only); use your own tile server for go-live |
| `HOME_BASE_PATH` | **The public homepage** (H1): the path it is served under. `/` for a plain install; `/erickshaw/` when the site lives under a prefix. The default in `.env.prod.example` is `/erickshaw/` |
| `HOME_CITIZEN_URL`, `HOME_OFFICER_URL` | Where the homepage's "new application", "citizen login" and "officer login" buttons go. The defaults follow `PUBLIC_BASE_URL` and the prefix. Set them when the portals are on **two** addresses (`CITIZEN_BASE_URL`, `OFFICER_BASE_URL`) |
| `HOME_SIGNUP_PATH`, `HOME_APPLY_URL_TEMPLATE`, `HOME_DEFAULT_LANG`, `HOME_UI` | Optional. The sign-up path (default `register`), how an application link is built (`{citizen}apply?kind={kind}`) the homepage's first language (`bn`) and its first style (`HOME_UI`: `classic`, `nothi` or `poth`; the administrator's default and `?ui=` override it once the page has loaded) |
| `PUBLIC_BASE_PATH` | The prefix of the **whole site** in production (default empty = the root). It is compiled into the frontend bundle as `VITE_BASE_PATH`, so **changing it needs a rebuild** (`--build`), not just a restart. See `docs/DEPLOY_SPECTRUMBD.md` |

If a required value is missing, `docker compose` stops immediately and names it ("set POSTGRES_PASSWORD").

> **HTTPS and the certificate.** The sign-in needs a secure browser context (PKCE uses `crypto.subtle`, which browsers hide on plain `http://` addresses), so the web container serves HTTPS and makes a **self-signed certificate** for the host in `PUBLIC_BASE_URL` at first start (kept in the `webcerts` volume). Browsers show a one-time warning ("Advanced → Proceed"); traffic is encrypted, but the certificate is not trusted. Port 80 only redirects to HTTPS. To use your own certificate, put `tls.crt` and `tls.key` into the `webcerts` volume (or mount them at `/etc/nginx/certs`) and redeploy; with a real domain see §8.

## 5. Deploy: one command (on the VM)

```bash
cd /opt/dscc
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
```
That is all. In order, Compose: starts the databases, Redis and the file store → creates the bucket → starts Keycloak and imports the realm → applies the database migrations → loads the masters (rules, fees, roles, permissions, zones, calendar) → configures Keycloak (redirect addresses, mail) → creates the first administrator → starts the API, workers and the web server. The one-time steps run on every `up` and are safe to repeat.

Watch it: `docker compose --env-file .env.prod -f docker-compose.prod.yml ps -a` (long-running services show `healthy`; `migrate`, `seed`, `minio-init`, `keycloak-config`, `bootstrap-admin` end as `exited (0)`), and `… logs -f <service>`.

Tip: to avoid typing the options, run once per login `export COMPOSE_FILE=docker-compose.prod.yml COMPOSE_ENV_FILES=.env.prod`, then plain `docker compose up -d --build`.

You can also run the whole install from your computer without logging in interactively (the build still runs on the VM):
```bash
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107 'cd /opt/dscc && docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build'
```

### One-shot script from your computer (zip + copy + unzip + deploy)
Once `.env.prod` exists on the VM (step 4, done once), every later release is:
```bash
VER=1.0.2; VM=spector@36.255.69.107
make package VERSION=$VER
scp -i ~/.ssh/cbrm -P 2222 dist-release/dscc-erickshaw-$VER.zip $VM:/opt/dscc/
ssh -i ~/.ssh/cbrm -p 2222 $VM "cd /opt/dscc && unzip -o dscc-erickshaw-$VER.zip >/dev/null \
  && docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build"
```

## 6. Check it works

On the VM:
```bash
cd /opt/dscc
infra/scripts/smoke-prod.sh .env.prod
```
It checks: the health endpoints; all four apps and their deep links; the Keycloak address (`PUBLIC_BASE_URL/auth/…`); static files; the file store behind its bucket path; that only the web port is published; that every service is healthy and every one-time step ended with 0. It ends with `smoke-prod: all checks passed`.

From your computer: `curl -I https://36.255.69.107/officer/` should answer `200` (or a redirect to Keycloak). If it times out, port 80 is blocked by the VM firewall or cloud security group.


The homepage's **configuration** (`config.js`) is written when the container starts, from the six
`HOME_*` variables; it is **never** edited by hand. After changing one of them, restart the web
container (`docker compose --env-file .env.prod -f docker-compose.prod.yml restart web`) — a
restart is enough for these, but a **rebuild** is needed if you change `PUBLIC_BASE_PATH`
(the prefix is compiled into the bundle).

If the site is served under a prefix (`/erickshaw/`), follow **`docs/DEPLOY_VM_GUIDE.md`**
(background: `docs/DEPLOY_SPECTRUMBD.md`).

**The public homepage (H1).** The citizen origin's root serves the homepage:
`curl -I https://36.255.69.107/` should answer `200` with `Content-Type: text/html`, and the body
must contain `data-page="home"`. The four security headers (`X-Content-Type-Options`,
`Referrer-Policy`, `X-Frame-Options`, `Content-Security-Policy`) must be there too — they live
in `infra/nginx/homepage_headers.conf` and every homepage location includes that file.
Then sign in:
1. Open **https://36.255.69.107/officer/** (accept the certificate warning).
2. Email = `BOOTSTRAP_ADMIN_EMAIL`, password = `BOOTSTRAP_ADMIN_PASSWORD`.
3. Keycloak asks for a **new password** and to set up **TOTP** (scan the QR with an authenticator app).
4. You land on the dashboard. Create the other staff under *Users* and give them roles (see `MANUALS.md`).
5. Citizens open **https://36.255.69.107/citizen/** and sign in with an emailed code (needs the Gmail settings).

After the first sign-in you can clear `BOOTSTRAP_ADMIN_PASSWORD` from `.env.prod`.

**The seeded administrators (every start).** The one-time service `seed-admins` runs after `seed` and `keycloak-config` on every `docker compose up` and creates the people in `SEED_ADMIN_EMAILS` (default: `shiblyahmed28@gmail.com` and `sis.sumon@gmail.com`) in Keycloak and in the application, with the role **`dscc_admin`** (it holds **every DSCC permission** and gets new ones automatically after each release), scope **ALL zones**, and also the DSCC work roles (`cro`, `officer`, `data_entry_operator`, `finance_officer`; X10.1 merged the Reviewer `verification_officer` into `officer`) so they can act on every DSCC step. Police steps are reached through the administrator override; police and manufacturer staff are created by their own organisation administrators (§12). Nothing is overwritten when it runs again. They have **no password in any file**: Keycloak emails each of them a link (valid 72 hours) to choose a password and enrol TOTP; if the mail was missed use *Forgot password* on the sign-in page, or on the VM run `docker compose run --rm seed-admins` again. Check it with `docker compose logs seed-admins` (lines `created`/`exists`/`emailed`). Needs the Gmail settings above, otherwise the mail is not sent and the log shows a `warning`.

### Give an admin full access and let them act on approvals

The first admin is created as `super_admin`. That role sees and manages everything (users, roles, masters, the **All** tab of Approvals) but is **not** an approver: a task is actionable only by a user who holds the role of its step (in the default chain `police_inspector` → `police_countersigner` → `officer` → `cro`) and covers the zone. Without those roles the Approvals inbox shows nothing under **Mine** / **Unclaimed**, and requests only appear under **All**.

**The seeded administrators above already hold all of these roles**, so this script is only for *other* people. Give each of them the approval-chain roles (scope ALL = every zone). Run on the VM, once per person, in `/opt/dscc`:
```bash
export COMPOSE_FILE=docker-compose.prod.yml COMPOSE_ENV_FILES=.env.prod
docker compose exec -T backend python manage.py shell <<'PY'
from apps.iam import access
from apps.iam.models import Role, User, UserRole

EMAILS = ["admin@example.com", "second.admin@example.com"]   # <- the admins to empower
# DSCC roles only: police steps belong to police accounts (a DSCC user may not hold a police role;
# an administrator can still act on such a step through the administrator override)
ROLES = ["super_admin", "officer", "cro", "data_entry_operator", "finance_officer"]

for email in EMAILS:
    user = User.objects.get(email__iexact=email)           # the person must have signed in once
    for code in ROLES:
        UserRole.objects.get_or_create(user=user, role=Role.objects.get(code=code), scope_type="ALL", scope_ids=[])
    access.bump_user_version(user.id)                       # drop the cached permissions now
    print(email, sorted(user.role_assignments.values_list("role__code", flat=True)))
PY
```
Then the admin signs out and in (permissions are cached for up to 60 seconds) and opens **Approvals**: a submitted application shows under **Unclaimed**, and can be claimed and approved step by step.

Notes:
- The same person can now act at every DSCC step. That is fine for a pilot or test; for real use give each role to a different person (*Users → Roles*), and keep `super_admin` for one or two administrators. Escalation needs a higher-ranked role than the acting one, and only `super_admin` can reassign tasks.
- The user must already exist in the application (created by `bootstrap-admin` or by *Users*, and signed in once). Add a second administrator by creating the user under *Users* with the `super_admin` role, then run the script for that email.
- The script is safe to run again (`get_or_create`). Remove a role from *Users → Roles* in the UI, not from the database.
- Applications still in **My drafts** are not in the inbox until submitted. A draft that failed on submit because of a missing encryption key (see Troubleshooting) must be submitted again.

## 7. Operate (on the VM)

| Task | Command (add `--env-file .env.prod -f docker-compose.prod.yml` after `docker compose`) |
| --- | --- |
| Status | `ps -a` |
| Logs | `logs -f backend` · `logs -f worker` · `logs --tail 200 keycloak` |
| Stop (keeps all data) | `down` |
| Start again | `up -d` |
| Restart one service | `restart backend` |
| Django shell / command | `exec backend python manage.py <command>` |
| **Upgrade** | repeat steps 1–3 (zip, `scp -P 2222`, `unzip -o`), then `up -d --build` (migrations run by themselves; data is kept) |
| Reload Keycloak settings after a mail or URL change | `run --rm keycloak-config` |

**Never run `down -v`** on a live system: `-v` deletes the database and file volumes.

**Backups.** Data lives in four volumes: `dscc-prod_pgdata` (application data), `dscc-prod_kcdata` (users and logins), `dscc-prod_miniodata` (uploaded files), `dscc-prod_redisdata` (queues; disposable).
```bash
mkdir -p ~/backups
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > ~/backups/app_$(date +%F).sql.gz
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -T keycloak-db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > ~/backups/kc_$(date +%F).sql.gz
docker run --rm -v dscc-prod_miniodata:/data -v ~/backups:/b alpine tar czf /b/files_$(date +%F).tgz -C /data .
```
Copy the backups to your computer with `scp -i ~/.ssh/cbrm -P 2222 spector@36.255.69.107:backups/* ./backups/`, and store **`.env.prod`** (especially `PII_ENCRYPTION_KEY` and `PII_HASH_PEPPER`) somewhere safe and separate from the data backups (`scp -i ~/.ssh/cbrm -P 2222 spector@36.255.69.107:/opt/dscc/.env.prod .`). Encrypted scheduled backups and a restore drill are planned in P7.3.

## 8. Optional: a real domain and certificate

If you later get a domain pointing at the VM, put a proxy on the VM in front and keep the stack private:
1. In `.env.prod` set `PUBLIC_BASE_URL=https://YOUR.DOMAIN`, `PUBLIC_PORT=8080`, `PUBLIC_HTTPS_PORT=8443`, `BIND_HOST=127.0.0.1`, `DJANGO_ALLOWED_HOSTS=YOUR.DOMAIN,localhost,127.0.0.1,backend`, both origin variables to `https://YOUR.DOMAIN`, and `DJANGO_SECURE_SSL_REDIRECT=true`, `DJANGO_SECURE_COOKIES=true`.
2. Run step 5 again (`up -d --build`: the address is compiled into the web app) and open ports 80 and 443 instead of exposing the stack directly.
3. Minimal Caddy (automatic certificates):
```
YOUR.DOMAIN {
    reverse_proxy https://127.0.0.1:8443 {
        transport http {
            tls_insecure_skip_verify
        }
    }
}
```
The stack answers plain HTTP with a redirect to HTTPS, so the proxy speaks HTTPS to it (use the HTTPS port of your `.env.prod`). For nginx use the complete site file [`infra/vm/nginx-new-server.conf`](infra/vm/nginx-new-server.conf) (port 80 and 443, the certificate, closed admin pages, the 210 MB upload limit), and set `TRUSTED_PROXY_COUNT=2`. On a server that already has a site for the domain add the snippet `infra/vm/nginx-spectrumbd.conf` instead.

## 9. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `ssh`/`scp`: `Connection refused` or timeout | Wrong port: use `ssh -p 2222` and `scp -P 2222`. Also check the firewall allows 2222 |
| `up` stops with `set X` | A required value in `.env.prod` is empty; fill it |
| `up` fails: `port is already allocated` / `address already in use` on 80 | Another program uses port 80 (`sudo ss -ltnp 'sport = :80'`); stop it, or change `PUBLIC_PORT` **and** `PUBLIC_BASE_URL` (e.g. `:8080`) and redeploy |
| Browser times out on `https://36.255.69.107/` | Port 443 blocked by the VM firewall / cloud security group, or `BIND_HOST` is not `0.0.0.0` |
| `keycloak-config` exits 1 | Keycloak was still importing the realm; it retries for 5 minutes by itself. If it still fails: `logs keycloak-config`, then `run --rm keycloak-config` |
| Sign-in does not redirect to Keycloak / nothing happens | The page was opened over plain `http://` (no secure context). Use `https://` |
| Login page says "Invalid redirect uri" | The address in the browser differs from `PUBLIC_BASE_URL` (a domain instead of the IP, or the other way round). Use the exact address, or change it and redeploy |
| Login says "HTTPS required" | `keycloak-config` did not run after an address change: `run --rm keycloak-config` |
| Blank page or API errors after changing the address | The old address is compiled into the web app: `up -d --build` |
| Files do not download | `PUBLIC_BASE_URL` must be the address the browser really uses (the file links are signed for it) |
| `worker`/`beat` keep restarting | `logs worker` shows the cause; usually a wrong secret or the database not ready |
| Map is grey | The tile server is unreachable from the user's browser; layers still draw. Set `VITE_MAP_TILE_URL` to a reachable tile server and rebuild |
| Build fails: disk full | `docker system df`; free space (`docker image prune`) — **do not** prune volumes |
| Approvals inbox is empty (Mine/Unclaimed), requests only under All | The admin has no role for the task's step: run the role script in §6 ("Give an admin full access…"), then sign out and in |
| Registration step fails with 500 / encryption error | `PII_ENCRYPTION_KEY` or `PII_HASH_PEPPER` in `.env.prod` lost its trailing `=` padding (base64). Restore the exact generated value, then `up -d` to recreate backend, worker and beat |
| Email codes do not arrive | Check the Gmail app password and `EMAIL_MODE=gmail`; `run --rm keycloak-config`, then `logs backend` |
| No SMS arrives (the real gateway, X8.2) | Check `SMS_PROVIDER=cloudxino`, `SMS_API_KEY` and `SMS_API_SECRET` in `.env.prod`; `docker compose exec -T backend python manage.py sms_test 01XXXXXXXXX` prints the gateway's own answer (never the key). `ip_not_whitelisted`: add the server's public address in the CloudXino portal. A wrong key or no credit shows as `FAILED_PROVIDER` in *Notifications → SMS log* and alerts `SMS_LOW_CREDIT_ALERT_EMAIL` (once an hour). The app refuses to start if the provider is `cloudxino` and the key or the secret is empty |
| Rotating the gateway key | Put the new key in `SMS_API_KEY` in `.env.prod` (never on a command line — a command line lands in the shell history and in `ps`), then `docker compose up -d` (the value is read at start-up) |

## 10. What is not covered yet

Besides the points below (as of the Revision W release, W7): there is **no real payment channel** and **no real NID service** (mock adapters only: production refuses `PAYMENT_MODE=mock` unless `PAYMENT_ALLOW_MOCK=true`); the browser end-to-end tests (`make e2e`) have not been run for W5–W7; the police ward-to-division map and the inspection places are placeholders until the police confirm them; the Gazette Form-3 plate and Form-4 layouts are not yet compared with the printed Gazette.

**The SMS gateway (X8.2).** A real gateway **is** available now: `SMS_PROVIDER=cloudxino` with sms.cloudxino.com. It is **off by default** (`mock`), so nothing reaches a phone until an operator asks for it. Two things are still open: a **login** one-time code by SMS (the citizen sign-in uses Keycloak's email-only flow; an SMS option there needs a custom Keycloak provider) and a **Bangla** SMS text (the gateway texts are English for now).

A trusted certificate and renewal (§8), encrypted scheduled backups with a restore drill, monitoring and alerts, a high-availability setup and a replacement for the archived MinIO project are planned in **P7.1/P7.3**. The first deployment is suited to a pilot or demo; read `docs/SECURITY.md` before going live with real personal data.

## 11. A second deployment next to an existing one (shifted ports, nothing shared)

Use this when the VM `36.255.69.107` **already runs a copy of the system** that must not be touched. The new copy lives in its own folder, its own Docker project (containers, volumes, network, image tags) and publishes **only two new ports**. The existing deployment keeps every port, volume and file it has now.

### 11.1 What is separate, and what the ports are

| | Existing deployment | New deployment (this section) |
| --- | --- | --- |
| Folder on the VM | `/opt/dscc` (**never touch**) | `/opt/dscc-b` |
| Docker project name | whatever it runs under (default `dscc-prod`) | **`dscc-b`** (set in `.env.prod` and in every command below) |
| Volumes / network | `dscc-prod_pgdata`, `dscc-prod_kcdata`, … | `dscc-b_pgdata`, `dscc-b_kcdata`, `dscc-b_miniodata`, `dscc-b_redisdata`, `dscc-b_webcerts`, network `dscc-b_default` |
| Image tags | `dscc/backend:prod`, `dscc/web:prod` | `dscc/backend:b1`, `dscc/web:b1` (`IMAGE_TAG`) |
| Secrets and data | its own | **new** secrets (`gen-secrets.sh`) and a **new, empty** database: nothing is copied from the old system |

Ports. In the production stack **only the web server publishes ports**; the database, Keycloak, backend, Redis and the file store stay on the private Docker network. So the ports you listed cannot clash with anything on the VM, because they are never opened:

| Service | Port you asked for | What happens in this deployment |
| --- | --- | --- |
| Web server (nginx), HTTP | **9080** | **Published** `9080`. Only redirects to HTTPS (and answers `/healthz`) |
| Web server (nginx), HTTPS | (new) **9443** | **Published** `9443`. **This is the address people use: `https://36.255.69.107:9443`** (sign-in needs HTTPS) |
| Keycloak | 9081 | **Not published.** Reached through the web server at `https://36.255.69.107:9443/auth/` (inside Docker it is `keycloak:8080`) |
| Backend (API) | 9000 | **Not published.** Reached at `https://36.255.69.107:9443/api/` (inside Docker `backend:8000`) |
| Database | 5433 | **Not published.** Inside Docker `db:5432`; use `$DC exec db psql …` on the VM when you need it |
| Frontend | 9173 | **Not a server.** The built apps are static files served by the web server at `/officer/`, `/citizen/`, `/field/` |
| Mailpit | 9025 | **Not part of production** (real mail goes through Gmail). The optional test catcher (`--profile mailtest`) would be at `https://36.255.69.107:9443/mailpit/`, never on its own port |
| Redis, file store (MinIO) | | Not published |

So the only ports to open in the VM firewall or cloud security group are **TCP 9443** and **TCP 9080**. If you really need the database, Keycloak or the API on their own host ports, say so: it needs an extra compose override and loopback-only binding, because publishing them is a security cost.

### 11.2 Before anything else: check the VM (read-only)

```bash
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107
df -h /var/lib/docker /opt | tail -n +2        # at least 40 GB free
free -m | head -2                              # at least 6 GB free RAM beside the old system
docker ps --format 'table {{.Names}}\t{{.Ports}}' > ~/before-docker-ps.txt && cat ~/before-docker-ps.txt
ls -d /opt/dscc*                               # /opt/dscc exists, /opt/dscc-b must NOT yet
```
Keep `~/before-docker-ps.txt`: after the deployment the old containers must look exactly the same.

Then, from the new copy's folder (after step 11.3) run the port and name check; it starts and stops nothing:
```bash
cd /opt/dscc-b
PROJECT=dscc-b infra/scripts/preflight-ports.sh 9080 9443
```
`preflight: OK to deploy` is what you want. `BUSY tcp/9080` or `tcp/9443` means another program has it: choose two other free ports (for example 9081 and 9444), use them for `PUBLIC_PORT` and `PUBLIC_HTTPS_PORT` and in `PUBLIC_BASE_URL` below, and run the check again. `TAKEN project 'dscc-b'` means that name already exists on the VM: pick a different `COMPOSE_PROJECT_NAME`. You can add the other numbers from your list to the command to see if they are in use (`… 9080 9443 5433 9025 9173 9000 9081`); they are not needed by this deployment, so a `BUSY` for those is only information.

### 11.3 Rules that protect the old system

- **Never unzip into `/opt/dscc`.** The new copy has its own folder `/opt/dscc-b`.
- Every Compose command here uses **`-p dscc-b`** (set once as `$DC` below). A command without it can act on the wrong project.
- **Never run `docker compose down -v`, `docker volume prune`, `docker system prune` or `docker image prune -a`** on this VM. The only `-v` allowed is in §11.9, with `-p dscc-b`, to delete the *new* copy.
- Do not edit or restart the old containers. This deployment never needs to.

### 11.4 Make the zip from this release (on your computer)

The shifted-port deployment needs two small changes in the stack (an `IMAGE_TAG` for the images and the HTTP redirect keeping the HTTPS port), so build the zip from a release that contains them:
```bash
cd dscc-erickshaw
make package VERSION=1.0.2             # prints the SHA-256
```

### 11.5 Copy and unzip into the new folder

```bash
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107 'sudo mkdir -p /opt/dscc-b && sudo chown spector:spector /opt/dscc-b'
scp -i ~/.ssh/cbrm -P 2222 dist-release/dscc-erickshaw-1.0.2.zip spector@36.255.69.107:/opt/dscc-b/
ssh -i ~/.ssh/cbrm -p 2222 spector@36.255.69.107 'cd /opt/dscc-b && sha256sum dscc-erickshaw-1.0.2.zip && unzip -o dscc-erickshaw-1.0.2.zip >/dev/null && ls'
```
(Compare the checksum with the one printed by `make package`.) Now run the check from §11.2.

### 11.6 Configure `.env.prod` for the new copy

```bash
cd /opt/dscc-b
cp .env.prod.example .env.prod && chmod 600 .env.prod
infra/scripts/gen-secrets.sh            # fresh secrets for THIS copy: do not reuse the old system's
nano .env.prod
```
Set the identity and address block exactly like this (everything else as in §4: the generated secrets, the bootstrap admin, Gmail):
```
COMPOSE_PROJECT_NAME=dscc-b
IMAGE_TAG=b1

PUBLIC_BASE_URL=https://36.255.69.107:9443
PUBLIC_PORT=9080
PUBLIC_HTTPS_PORT=9443
BIND_HOST=0.0.0.0
DJANGO_ALLOWED_HOSTS=36.255.69.107,localhost,127.0.0.1,backend
DJANGO_CSRF_TRUSTED_ORIGINS=https://36.255.69.107:9443
DJANGO_CORS_ALLOWED_ORIGINS=https://36.255.69.107:9443
DJANGO_SECURE_SSL_REDIRECT=false
DJANGO_SECURE_COOKIES=true
```
`PUBLIC_BASE_URL` must now include **`:9443`** and match the address typed in the browser exactly (Keycloak's redirect addresses, the file links and the certificate are built from it). Back up the new `PII_ENCRYPTION_KEY` and `PII_HASH_PEPPER` as in §7.

### 11.7 Deploy

(The `seed-admins` step of §6 runs here too, so `SEED_ADMIN_EMAILS` applies to the second copy as well; the emailed link uses this copy's `PUBLIC_BASE_URL`.)

```bash
cd /opt/dscc-b
DC="docker compose -p dscc-b --env-file .env.prod -f docker-compose.prod.yml"
$DC config | head -1                                   # must print: name: dscc-b
$DC config | grep -E 'published:|image: dscc/(backend|web)'   # 9080, 9443 and the :b1 images only
$DC up -d --build
```
Check the two `config` lines before `up`: the name must be `dscc-b`, and only `9080` and `9443` may appear as `published`. The first build takes 20–25 minutes and runs next to the old system, so it will use CPU and RAM; the old system keeps running. Watch it with `$DC ps -a` (long-running services `healthy`, one-shots `exited (0)`).

### 11.8 Check that the new copy works and the old one did not change

```bash
cd /opt/dscc-b
infra/scripts/smoke-prod.sh .env.prod                  # uses 9080/9443 and project dscc-b from .env.prod
curl -kI https://36.255.69.107:9443/officer/           # 200 (or a redirect to Keycloak)
curl -sI http://36.255.69.107:9080/officer/ | head -3  # 301 to https://36.255.69.107:9443/officer/
docker ps --format 'table {{.Names}}\t{{.Ports}}' > ~/after-docker-ps.txt
diff <(grep -v dscc-b ~/before-docker-ps.txt) <(grep -v dscc-b ~/after-docker-ps.txt) && echo "old containers unchanged"
```
Also open the old system's address in a browser as before: it must answer as it did. The new containers all start with `dscc-b-`.

Sign in at **`https://36.255.69.107:9443/officer/`** (accept the certificate warning for this address). Email = `BOOTSTRAP_ADMIN_EMAIL`, password = `BOOTSTRAP_ADMIN_PASSWORD`; Keycloak then asks for a new password and TOTP, as in §6. The role script of §6 works unchanged if you prefix the command with `$DC`.

> **Cookies are shared between ports.** Browsers keep cookies per *host name*, not per port, so the old system (`https://36.255.69.107`) and the new one (`https://36.255.69.107:9443`) can overwrite each other's sign-in cookies if both are open in the same browser profile. Open the new one in a **private window or a separate browser profile**, and do not sign in to both in the same window.

### 11.9 Operate and remove (only this copy)

Run these in `/opt/dscc-b` with the same `DC` line as in §11.7:

| Task | Command |
| --- | --- |
| Status / logs | `$DC ps -a` · `$DC logs -f backend` · `$DC logs --tail 200 keycloak` |
| Stop (keeps data) / start | `$DC down` · `$DC up -d` |
| Upgrade | repeat §11.4–11.5 (new zip, `unzip -o` into `/opt/dscc-b`), set a new `IMAGE_TAG` (for example `b2`), then `$DC up -d --build` |
| Reload Keycloak settings after a mail or address change | `$DC run --rm keycloak-config` |
| Backups | as in §7 but with the project's volume names, e.g. `docker run --rm -v dscc-b_miniodata:/data -v ~/backups:/b alpine tar czf /b/files_b_$(date +%F).tgz -C /data .`, and `$DC exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \| gzip > ~/backups/app_b_$(date +%F).sql.gz` |
| **Remove the new copy completely** (destroys its data, after a backup; the old system is not affected) | `docker compose -p dscc-b --env-file .env.prod -f docker-compose.prod.yml down -v` then `docker rmi dscc/backend:b1 dscc/web:b1` and `rm -rf /opt/dscc-b`. The `-p dscc-b` is what keeps this away from the old volumes |

### 11.10 Troubleshooting this setup

| Symptom | Cause and fix |
| --- | --- |
| `up` fails: `port is already allocated` on 9080 or 9443 | Another program has it. Run `infra/scripts/preflight-ports.sh 9080 9443`, choose free ports, change `PUBLIC_PORT`, `PUBLIC_HTTPS_PORT` **and** the three URL settings, then `$DC up -d --build` |
| `http://…:9080/…` redirects to a page without `:9443` (or to the old system) | The web image is from before this release (its redirect drops the port). Rebuild from the §11.4 zip: `$DC up -d --build` |
| `$DC config` shows `name: dscc-prod` | `COMPOSE_PROJECT_NAME` is missing in `.env.prod` or `-p dscc-b` was left out. **Stop and fix this before `up`**, otherwise the old system's volumes would be reused |
| Login says "Invalid redirect uri" | `PUBLIC_BASE_URL` lacks `:9443` or differs from the address in the browser. Fix it, then `$DC run --rm keycloak-config` and `$DC up -d --build` (the address is built into the web app) |
| Sign-in loops, or "cookie not found", after using both systems | The two systems share cookies on the same host. Use a private window or another browser profile for the new one |
| Everything else | As in §9, with `$DC` in front and `9443` in the address |

Nothing in this section changes the old system: no file in `/opt/dscc`, no container, volume, network, image tag or published port of it.


## 12. Upgrading an existing deployment to the Revision W release (W0–W7)

Use this when a system from before Revision W (the older P/R releases) is already running. The normal upgrade of §7 does the technical work by itself (the migrations and the loading of masters run on `up`); this section lists **what changed, what to check and what only a person can do**.

### 12.1 Before you start
1. **Back up** (§7 *Backups*): the application database, the Keycloak database, the files and `.env.prod`. The new migrations are reversible, but a backup is the only real way back.
2. Read the template again: `diff .env.prod.example .env.prod` shows new variables. New in this release: `SUPER_ADMIN_*`, `CITIZEN_BASE_URL`, `OFFICER_BASE_URL`, `OFFICER_PORT`, `OFFICER_HTTPS_PORT`, `SMS_PROVIDER` (§4). Remove `QR_SIGNING_PRIVATE_KEY` (retired).
3. If you chose **two addresses** for the portals, open the officer ports and add both origins to the CSRF and CORS lists, or the officer portal will refuse to sign in.

### 12.2 Upgrade
Repeat §1–§3 (zip, `scp -P 2222`, `unzip -o`), then:
```bash
cd /opt/dscc
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml restart worker beat
```
`migrate` applies the Revision W migrations (organisations and roles, settings registry, payees and channels, refunds and reconciliation, manufacturers and chassis, the new application lifecycle with its status history, police divisions and booking, fitness renewal, the fee deadline, the document handover) and `seed` loads the new masters. Both run on every `up`; the restart of `worker` and `beat` makes them pick up the **new nightly jobs**:

| Job (Asia/Dhaka) | What it does |
| --- | --- |
| 01:00–02:45 `compliance.*` | annual cycles, renewal reminders and status, fitness expiry, end of economic life |
| 03:00 `compliance.fitness_renewal_reminders` | tells owners 60, 30 and 7 days before the fitness certificate ends (Police setting) |
| 07:00 `workflow.decision_clock` | the 30-working-day decision clock: warnings and escalation |
| 07:30 `workflow.registration_fee_deadlines` | the registration-fee reminder and, if switched on, the automatic cancel |
| every 15 min | `police.send_booking_reminders`, `workflow.resume_stalled_payments`, `finance.poll_payments`, `notify.dispatch_due`, `workflow.refresh_sla` |
| daily | `workflow.expire_forms`, `workflow.nid_limit_scan`, `person.hub_resync` (only with the hub on), `fleet.expire_licences` |

Check that `beat` is healthy and that `logs --tail 50 beat` shows the schedule loading without an error.

**Citizen sign-in (ADR-W-033), once:** `up` runs `keycloak-config`, which adds the `citizen` role to the running realm; check that it exited 0. Then mark the existing citizen logins:
```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python manage.py mark_citizen_logins
```
Afterwards check by hand that a citizen signs in with the password alone and that a staff user is still asked for the authenticator code.

### 12.3 Check after the upgrade
```bash
infra/scripts/smoke-prod.sh .env.prod
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python manage.py check
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python manage.py makemigrations --check --dry-run
```
Then sign in as a DSCC administrator and open the officer portal (and, with two addresses, both). The smoke script checks the main address; open the officer address by hand.

### 12.4 What only a person can set up
Revision W moves much of the day-to-day setup into the screens. After the first upgrade, in this order:

1. **Roles and organisations.** Roles were renamed (`dscc_admin`, `verification_officer`, `cro`, `data_entry_operator`, `finance_officer`, `collection_desk`, `police_admin`, `police_inspector`, `police_countersigner`, `police_operator`, `police_viewer`, `manufacturer_admin`, `manufacturer_user`, …). An existing user keeps no police rights: the **police administrator** (create it under *Users* with the role `police_admin`) creates the police staff. Give a police officer the **`POLICE_DIVISION`** scope of their division (scope `ALL` sees every division). The collection desk needs the role `collection_desk` in its zone.
2. **Police setup** (Police administrator, Officer portal): *Police divisions* → confirm the ward-to-division map (every line starts as "to review"), enter each inspection place's address and its latitude and longitude, then *Inspection slots* → publish the first slots. Until then citizens cannot book an inspection time.
3. **DSCC settings** (Settings → DSCC): the registration-fee deadline, reminder and automatic cancel (`REG_FEE_DEADLINE_DAYS`, `REG_FEE_REMINDER_DAYS`, `REG_FEE_AUTO_CANCEL`; 0 days = no deadline), `STRAIGHT_THROUGH_TO_CRO` (off), the plate template (`PLATE_TEMPLATE`: DSCC yellow or Gazette Form-3), the zone source (`ZONE_SOURCE`), whether citizens may download the card and the Blue Book (`CITIZEN_CAN_DOWNLOAD_CARD`, `CITIZEN_CAN_DOWNLOAD_BLUEBOOK`, both off), the Bangla-input rule and the document picture limits.
4. **Police settings** (Settings → Police): fitness validity, renewal reminder days (60, 30, 7), re-inspection and its fee, who may countersign (same officer / same division), booking mode and task assignment, the inspection checklist.
5. **Fees and payees** (Finance): check every fee amount and that each fee names its payee (DSCC or Government treasury); real payment channels need their credentials (`docs/integrations/PAYMENTS.md`).
6. **Signatories and the plate/card text** (Settings → Signatory, Plate, Registration card): the plate and card cannot be printed without a signatory.
7. **Notifications** (Settings → Notifications): the matrix decides who is told what, by email, in-app, or SMS. With `SMS_PROVIDER=mock` nothing reaches a phone.

### 12.5 Handing documents over (collection desk)
After a registration is issued the application waits at **Ready for collection**. The collection desk opens the *Collection* task, chooses **Email** (or SMS once a real gateway exists), sends the code to the owner, the owner tells it at the desk, and the officer ticks what is handed over. The step cannot be finished any other way. A wrong code five times closes that handover; start a new one.

### 12.6 Development tools that must not be used on this system
`make simulate-application`, `make simulate-days`, `make purge-demo`, `make setup-dev`, the mock payment buttons (unless `PAYMENT_ALLOW_MOCK=true` for a demo) and the *Dev → SMS outbox* page are for development. `simulate-days` and the simulators **write to the database**; the purge command refuses to run when `DEBUG` is off, and must stay that way.

### 12.7 Going back
Migrations are reversible (`docker compose … exec backend python manage.py migrate <app> <previous>`), but data created with the new features (bookings, handovers, refunds) would be lost and the older code does not know the new statuses. The supported way back is the backup from §12.1 restored into the previous release.

## 13. Upgrading from W0–W7 to the W8 code

> **Not for a public server yet.** W9–W11 are partly built (Revision X rebuilds them); all code is on `master`. A server that ran the **first** W10 code has an endpoint with which a police user could mark **any** invoice paid; it is removed in the current code. Update or stop such a server before real use.

After the normal upgrade steps of §12:

```bash
python manage.py migrate                  # includes compliance 0006 (REN- numbers) and fleet 0017 (old registration numbers)
python manage.py seed_roles --add-missing # officer gets application.create_counter, data_entry_operator gets page.vehicles
python manage.py seed_fees                # the transfer fee (500 + VAT) is priced if nobody has edited the pending row
python manage.py seed_policies            # transfers use fee → verification; requests already open keep their steps
python manage.py seed_templates           # adds new events; it does not change saved texts
```

Saved notification texts are kept, so an older database's suspension and cancellation messages do not give the reason: correct them in Settings → Notifications. `seed_templates --reset` restores **all** texts, edited ones too.

## 14. Upgrading to the X2.3 code (counter payments from the application screen)

After the normal upgrade steps of §12:

```bash
python manage.py seed_permissions         # nothing new is registered, but run it so the registry and the table agree
python manage.py seed_roles --add-missing # officer gets page.revenue, payment.record_counter and payment.record_dscc
```

Without the second command the officers of an existing server see no payment panel on the application and task screens. A custom role (one an administrator built) is not changed: give it those permissions in Administration → Roles. No migration is needed. Since X2.3 a counter receipt number on a transfer or duplicate request is accepted only from a user who holds `payment.record_counter` **and** the payee's own permission (`payment.record_dscc` or `payment.record_police`); a staff user without both gets `PAYEE_OPERATOR_REQUIRED` (403).

## 15. Upgrading to the X2.5 code (the city identity as settings)

After the normal upgrade steps of §12:

```bash
python manage.py seed_settings            # the city group, with today's DSCC values as defaults
python manage.py seed_permissions         # settings.dscc.city
python manage.py seed_roles --add-missing # the DSCC administrator gets it
```

Nothing changes on screen until an administrator edits **Settings → City identity**. A change of the **city code** affects new registration and driver numbers only. The logo is uploaded on the same page (PNG, JPEG or WebP, at most 2 MB). `DEFAULT_FROM_EMAIL` in `.env.prod` should carry the corporation's name (the built-in default is now neutral). Notification texts saved before X2.5 keep their old words; the default texts use the city variables.

## 16. Upgrading to the X2.6 code (per-NID limits and the national hub)

After the normal upgrade steps of §12:

```bash
python manage.py seed_settings            # group nid_limits: NID_LIMIT_<KIND> and _MODE
python manage.py seed_permissions         # settings.dscc.nid_limits
python manage.py seed_roles --add-missing # the DSCC administrator gets it
```

New environment values (`.env.prod`; all optional while there is no real hub):

| Variable | Meaning |
| --- | --- |
| `HUB_ENABLED` | `true` sends and asks per-NID counts at the national hub; `false` (the production default) keeps everything on the server |
| `HUB_URL` | The hub's base address (`…/api/v1/hub/report/` and `/totals/` are called) |
| `HUB_API_KEY` | This city's key at the hub (a secret) |
| `NATIONAL_NID_PEPPER` | The pepper every city uses for the hub's NID hashes (a secret, the same in every city, different from `PII_HASH_PEPPER`) |
| `HUB_FAIL_MODE` | `ALLOW` (default: go on, flag the application `HUB_UNAVAILABLE`) or `BLOCK` (refuse while the hub cannot be reached) |
| `HUB_TIMEOUT_SECONDS`, `HUB_CACHE_SECONDS`, `HUB_DOWN_SECONDS` | 3, 30 and 15 by default (after a failed call the hub is not asked again for `HUB_DOWN_SECONDS`) |
| `NIDMOCK_HUB_RATE_LIMIT_PER_MINUTE` | mock hub only: calls a minute per city (6000) |

After switching the hub on, run `python manage.py hub_sync` once to report every person's counts. Restart `worker` and `beat`. The mock hub runs only inside the dev/demo `nidmock` service (`make nidmock-seed` creates its cities DSCC, DNCC and CCC); it is never part of the production stack.

## 17. Upgrading to the X4.1 code (traffic cases and fines)

After the normal upgrade steps of §12 (`migrate` applies `enforcement/0007`, `iam/0020`, `notify/0004`):

```bash
python manage.py seed_settings    # ENF_DRIVER_PAYS_WHEN_IDENTIFIED, ENF_UNPAID_FINE_BLOCKS_SERVICES, ENF_FINE_DUE_DAYS, ENF_FINE_REMINDER_DAYS, ENF_FINE_OVERDUE_REMINDER_DAYS
python manage.py seed_permissions # drops case.action_suspend and case.action_fine
python manage.py seed_templates   # the vehicle-owner notice, the fine reminder, the SMS texts
```

Restart `worker` and `beat` (a daily fine-reminder job at 08:00). Notification texts an administrator edited keep their words; `seed_templates --reset` restores every default.

## 18. Upgrading to the X4.2 code (accidents and enforcement records)

After the normal upgrade steps of §12 (`migrate` applies `enforcement/0008`–`0010`: accident vehicles and people move into their own tables):

```bash
python manage.py seed_permissions         # accident.manage
python manage.py seed_roles --add-missing # case officer and police administrator get it
python manage.py seed_templates           # the notice to the driver involved
```

Restart `worker` and `beat`.

## 19. Starter demo data (X9.2)

`make seed-starter` (or `docker compose --profile starter run --rm seed-starter`) loads the starter data set through the real workflow. It is for a development or demonstration build only: it refuses to run unless `DJANGO_DEBUG=true` and `PAYMENT_MODE=mock`, so it never runs on a production server. Run `make seed` and make sure an administrator exists first. It is safe to repeat. The sale codes of the two sold chassis are written once to `backend/starter_sale_codes.local.txt` (git-ignored; keep it local).

## 19a. Demonstration data (X10.4)

Without the `demo` profile no demo data is made. The base stack only makes the masters and the administrators (`SUPER_ADMIN_*`, `DSCC_ADMIN_*`, `POLICE_ADMIN_*`; temporary passwords, ADR-X97).

**Local (development):** put `SUPER_ADMIN_PASSWORD` and `DEMO_STAFF_PASSWORD` (12+ characters) in `.env`, then `make up-demo` (or `make demo-seed` on a running stack). It takes several minutes.

**A demonstration server (production settings):** in `.env.prod` set `ALLOW_DEMO_SEED=true`, `PAYMENT_MODE=mock`, `PAYMENT_ALLOW_MOCK=true`, `SUPER_ADMIN_PASSWORD` and `DEMO_STAFF_PASSWORD`, make the sheet folder writable for the application user (`mkdir -p backups && sudo chown 1000 backups`), then `docker compose -f docker-compose.prod.yml --env-file .env.prod --profile demo up -d`. Never on a real installation. Keep `ALLOW_DEMO_SEED=true` as long as the demo records stay: while it is on, a real gateway never texts the demo mobiles (`013000…`), which may belong to real people; demo e-mail addresses end in `.example` and are not delivered.

The demo logins, registration numbers, QR links and the sale codes of the free chassis are in `backups/demo-sheet.md` (no passwords). Staff and manufacturer logins set up an authenticator app at the first sign-in. The annual renewal report stays empty until about ten months after seeding (a cycle opens 60 days before a registration's first anniversary). Running it again changes nothing; a run that was stopped is finished by running it again. `seed_demo --reset` is for a development build that holds demo data only.

## 20. Upgrading to the X10.2 code (ports from `.env`, the mock NID portal on its own port)

**Production (`docker-compose.prod.yml`, `.env.prod`) is unchanged**: its ports are as before and the mock NID portal is not part of it.

For a **development or demo** stack (`docker-compose.yml`):

1. In `.env`, delete or empty the old literal address lines so they follow the ports: `PUBLIC_BASE_URL`, `CITIZEN_BASE_URL`, `OFFICER_BASE_URL`, `KEYCLOAK_PUBLIC_URL`, `HOME_CITIZEN_URL`, `HOME_OFFICER_URL`, `S3_PUBLIC_ENDPOINT`, `VITE_KEYCLOAK_URL`. Keep a line only where the browser reaches the service another way (a LAN address, a proxy). The old port names `POSTGRES_HOST_PORT`, `MINIO_API_HOST_PORT`, `MINIO_CONSOLE_HOST_PORT` and `MAILPIT_UI_HOST_PORT` still work; the new names win.
2. `make down && make up` (no volume is deleted). `make ports` must print no warning.
3. The mock NID portal is now at `http://localhost:8030/` (`NIDMOCK_PORT`). `/nidmock/…` on both portals answers 302 to it for one release. With `BIND_HOST=0.0.0.0` open that port too, set `NIDMOCK_PUBLIC_URL`, and change `NIDMOCK_API_KEY`: the mock's API is published on that port.
4. Its sign-in cookie has a new name, so its users sign in once more.

## 21. Upgrading to the mobile app server part (M0.3)

`up -d --build` is enough: `keycloak-config` enables the client `officer-mobile` (with the app's redirect `bd.gov.dscc.erickshaw:/oauthredirect`) and creates `citizen-mobile`, both on the portals' login flow (password; the authenticator code for staff). No new setting is needed. `KEYCLOAK_EXTRA_ISSUERS` is a development tool and the production settings refuse it. Check: `curl https://<domain>/erickshaw/api/v1/mobile/health/` answers `{"status":"ok","service":"dscc-mobile"}`.

## 22. Upgrading to the X12.2 code (the appearance editor)

`up -d --build` runs the migration (`core/0019`) and the seeds add the permissions `appearance.manage` and `appearance.publish` (super admin and DSCC admin). The three pages (homepage excepted until X12.6) link `GET /api/v1/public/appearance.css`. **A front proxy or CDN must not keep that file for longer than it takes to revalidate it**: the server sends `Cache-Control: public, no-cache` and an `ETag`, so a browser asks every time and gets a short `304`; a cache that ignores `no-cache` would show an old look after a publish. The bundled nginx caches nothing here. Check: publish a change in Master settings → Appearance, reload a page in a second browser: the new colours show at once.

## 23. The look of the system: setting the default on the VM (X12.6, X12.7)

Three looks exist: `classic` (the built-in one), `nothi` (City File) and `poth` (Path). Nothing needs a deploy to change them.

**Set the default for everyone.** Sign in as the DSCC administrator (or the super admin): **Master settings → Appearance** → *Default look for everyone* → choose `poth` or `nothi` → save. Staff, citizens and the public homepage follow it. *Users may choose their own look* (off: everybody sees the default) and *Styles on offer to users* are on the same page. Nothing is lost by changing it back.

**Try it without changing anything.** Add `?ui=poth` (or `?ui=nothi`, `?ui=classic`) to any address, for example `https://<server>/erickshaw/?ui=poth`; the choice lasts for that browser tab. The same on the officer and citizen portals.

**Recolour a look.** Master settings → Appearance → the look's editor: change the colours, the page refuses colours that cannot be read (contrast gate), *Publish*. Every page picks the published colours up on its next load. *Restore* returns to an earlier version; *Reset to default* returns to the built-in colours.

**The homepage** (`homepage/`) uses the administrator's default too, read from the appearance API of the same server. `HOME_UI` in `.env.prod` (`classic`, `nothi` or `poth`) is only its first look while the page loads and when the API cannot be reached.

**Caching of `appearance.css`.** The file `GET /api/v1/public/appearance.css` carries `Cache-Control: public, no-cache` and an `ETag`: a browser asks every time and gets a short `304 Not Modified` when nothing changed. **A front proxy or CDN in front of the server must not keep it for longer than its ETag allows** (no `proxy_cache_valid`, no "cache everything" rule for `*.css`, no `immutable` override); a cache that ignores `no-cache` shows the old colours after a publish. The bundled nginx caches nothing here. Check after a publish: reload a page in a second browser, the new colours show at once, and `curl -sI <server>/api/v1/public/appearance.css` shows the `ETag`.

**Browser tests in a style.** `make e2e-style STYLE=poth FULL=1` (and `nothi`) runs the whole browser suite with that look as the default for everyone and user switching off, then puts the two settings back. Run it only on a development stack, never on a server with real data.

## 24. Upgrading past the backlog fixes (2026-12-24)

No migration and no seed step. The one new item is a DSCC setting, **End-of-life warnings** (`LIFE_WARNING_DAYS`, default 90 and 30 days). The four "adapter on" switches under Settings → System did nothing and are gone; to stop text messages use **Text messages on** (`SMS_ENABLED`). API answers to signed-in users are now sent with `Cache-Control: private, no-store`; do not override it in a proxy.

**Running the tests on a development machine:** set `S3_TEST_BUCKET` in `.env` to the bucket name followed by `-test` (for example `dscc-er-test`) and run `make up`. Without it `minio-init` does not let the app user write to the test bucket and every test that stores a file fails with `AccessDenied`. Leave it empty on a server.

## 25. Upgrading to the X18 code (performance, production settings check)

`up -d --build`, then `docker compose exec backend python manage.py migrate` (three new indexes: `workflow.0021`, `finance.0020`, `fleet.0029`; each takes seconds on a table of 100,000 rows). Before going live run `docker compose exec -e ENV=production backend python manage.py check --deploy`: it fails (`dscc.P001` to `dscc.P009`) when DEBUG is on, the secret key is the default or short, the allowed hosts are not set, `DEMO_ANY_INSPECTION_DATE` or `COUNTERSIGN_SAME_OFFICER_ALLOWED` is on, or the mock payment or the mock NID check is on. A demonstration server keeps the mocks only by saying so: `PAYMENT_ALLOW_MOCK=true` and `NID_ALLOW_MOCK=true` in `.env.prod`. New master settings (no action needed): `CITIZEN_HIDDEN_STATES` (statuses a citizen does not see; empty), `SECURITY_CSP_MODE` and `SMS_SEND_BANGLA` from X18-T7.

## 26. Upgrading to the X11 code (final review)

```bash
scripts/vm/backup.sh
$D up -d --build                       # runs migrate (notify.0009), the seeds and the settings
$D exec backend python manage.py seed_roles --add-missing
```

- **Migration** `notify.0009` corrects the stored text of the approval SMS; a text an administrator edited is left alone.
- **New settings** (seeded with today's values, no action needed): `REJECT_REASON_MIN_CHARS` (20), `CHASSIS_SALE_CODE_MIN_LENGTH` (6), `EXPORT_KEPT_HOURS` (24).
- **Area list:** the seeds add DSCC's 775 areas (mahallas) once. Areas a ward already has are left as they are; the import can be rolled back in *Settings → Geography → Areas*.
- **Homepage:** an existing site keeps its own text. Correct the order of the registration steps in *Master settings → Homepage management* (inspection, registration fee, DSCC's check, decision) and publish.
- **Chip keys:** with real chips set `TAG_KEYS_HOST_FILE` as well as `TAG_KEYS_FILE` (§4). The production check (`check --deploy`, `dscc.P009`) refuses a key file that other users can read: `chown 1000` and `chmod 0400`.
- **Your own nginx:** nothing to change. Do not cache the homepage's `js` and `css` in it: they are sent with `no-cache` and an ETag, so an upgrade shows at once.

### Check after the upgrade

| Check | Expected |
| --- | --- |
| `$D ps -a` | long-running services `healthy`, one-time services `exited (0)` |
| `curl https://<address>/api/v1/health/` | HTTP 200 |
| `curl https://<address>/api/v1/mobile/health/` | `{"status":"ok","service":"dscc-mobile"}` |
| Mobile sign-in (only when the app is used) | in the Keycloak realm the clients `citizen-mobile` and `officer-mobile` are enabled; sign in once with the app built with `make mobile-run FLAVOR=live` |
| Officer portal → Approvals, Reports → an export | the list opens; the file downloads |

## 27. Changing the SMS provider to CloudXino (2026-12-25)

sendmysms.net is no longer supported: with `SMS_PROVIDER=sendmysms` the app refuses to start. In `.env.prod`, before the upgrade:

1. Remove `SMS_API_USER` and `SMS_HTTP_METHOD`.
2. Set `SMS_API_URL=https://sms.cloudxino.com/api/v1/sms/send`, or remove the line.
3. Type `SMS_API_KEY` and `SMS_API_SECRET` (from the CloudXino portal) and set `SMS_PROVIDER=cloudxino`.

After the upgrade `scripts/vm/set-keys.sh` does all three steps and hides what you type. If the CloudXino account uses the IP whitelist, add the server's public address there. Then run `sms_preflight` and `sms_test` ([checklist](docs/SMS_TEST_CHECKLIST.md)).

## 28. Upgrading to the DSCC Ride code (RD1.1 to RD1.3)

**Before the upgrade:** add `RIDE_JWT_SIGNING_KEY` to `.env.prod`, a random secret of 32 characters or more (for example from `openssl rand -hex 32`). Without it Compose and the API refuse to start, also while the module is off.

The upgrade adds tables, permissions and settings; `migrate` and `seed` do it. The module stays off: `RIDE_ENABLED` is off, there is no tariff, and nothing changes for citizens until an administrator switches it on (Master settings → DSCC → Ride).

**Before it is switched on:** a tariff that a second person approved (Ride → Ride tariff), and at least one service area and some landmarks (Ride → Places and service areas).

**The web socket service** `ride-rt` starts with the stack (`$D up -d`). Behind another nginx (the VM), add the block `/erickshaw/ride/ws/` of `infra/vm/nginx-spectrumbd.conf`, then `nginx -t` and reload. Push is optional: `FCM_*` in `.env.prod.example`.

**The routing server** (optional). Without it every distance is the straight line times a setting, and the fare is shown as "about". To have road distances (about 300 MB to download, 2 GB of disk, 4 GB of RAM while building):

1. `COMPOSE="$D" infra/scripts/osrm-prepare.sh`
2. In `.env.prod`: `OSRM_URL=http://osrm:5000`
3. `$D --profile ride up -d osrm`, then `$D up -d backend`

The server is not reachable from outside. Run step 1 again for a newer map. If it stops, fares go on as estimates.
