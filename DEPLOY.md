# DEPLOY.md — deploy the whole system to the VM 36.255.69.107 (zip → scp → unzip → docker compose)

The complete system (database, Keycloak login, file store, API, background workers, the four web apps and the web server) runs from **one file**, `docker-compose.prod.yml`, with **one command**. Nothing needs to be installed on the VM except Docker and `unzip`.

This guide is written for one concrete target:

| | |
| --- | --- |
| VM | `36.255.69.107` |
| SSH port | **2222** (not 22) |
| Copy method | `scp` (note: `scp` takes **`-P`** capital, `ssh` takes **`-p`** lowercase) |
| Address people use | **`https://36.255.69.107`** (port 443, self-signed certificate; port 80 only redirects) |
| Settings | the defaults of `.env.prod.example`: `PUBLIC_PORT=80`, `PUBLIC_HTTPS_PORT=443`, `BIND_HOST=0.0.0.0`; TLS with a self-signed certificate made by the web container |

The login is `spector` (member of the `docker` group) and the SSH key is `~/.ssh/cbrm`; the project lives in `/opt/dscc`. One-time, as an admin on the VM: `sudo chown spector:spector /opt/dscc`.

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
  -x '.git/*' '.env' '.env.*' '*/node_modules/*' 'frontend/dist/*' 'backups/*' '*/__pycache__/*' 'dist-release/*' '*.zip'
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
| `POSTGRES_PASSWORD`, `KC_DB_PASSWORD`, `KC_BOOTSTRAP_ADMIN_PASSWORD`, `KEYCLOAK_ADMIN_CLIENT_SECRET`, `MINIO_ROOT_PASSWORD`, `S3_SECRET_KEY`, `DJANGO_SECRET_KEY` | From `gen-secrets.sh` |
| `PII_ENCRYPTION_KEY`, `PII_HASH_PEPPER`, `QR_SIGNING_PRIVATE_KEY` | From `gen-secrets.sh`. **Back them up now** (§7): losing the first two makes stored NIDs unreadable (since R2.2 `QR_SIGNING_PRIVATE_KEY` no longer affects printed QR codes: they hold only a random token) |
| `EMAIL_MODE=gmail`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | The sending Gmail/Workspace account and its **app password** (login codes for citizens are emailed). `mailpit` is refused in production |
| `VITE_MAP_TILE_URL` | Map tiles. The default is OpenStreetMap's public server (light use only); use your own tile server for go-live |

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

Then sign in:
1. Open **https://36.255.69.107/officer/** (accept the certificate warning).
2. Email = `BOOTSTRAP_ADMIN_EMAIL`, password = `BOOTSTRAP_ADMIN_PASSWORD`.
3. Keycloak asks for a **new password** and to set up **TOTP** (scan the QR with an authenticator app).
4. You land on the dashboard. Create the other staff under *Users* and give them roles (see `MANUALS.md`).
5. Citizens open **https://36.255.69.107/citizen/** and sign in with an emailed code (needs the Gmail settings).

After the first sign-in you can clear `BOOTSTRAP_ADMIN_PASSWORD` from `.env.prod`.

### Give an admin full access and let them act on approvals

The first admin is created as `super_admin`. That role sees and manages everything (users, roles, masters, the **All** tab of Approvals) but is **not** an approver: a task is actionable only by a user who holds the role of its step (`reviewer` → `inspector` → `traffic_countersigner` → `approver`, in the default chain) and covers the zone. Without those roles the Approvals inbox shows nothing under **Mine** / **Unclaimed**, and requests only appear under **All**.

Give each admin the approval-chain roles (scope ALL = every zone). Run on the VM, once per admin, in `/opt/dscc`:
```bash
export COMPOSE_FILE=docker-compose.prod.yml COMPOSE_ENV_FILES=.env.prod
docker compose exec -T backend python manage.py shell <<'PY'
from apps.iam import access
from apps.iam.models import Role, User, UserRole

EMAILS = ["admin@example.com", "second.admin@example.com"]   # <- the admins to empower
ROLES = ["super_admin", "reviewer", "inspector", "traffic_countersigner", "approver",
         "officer", "operator", "tax_officer", "enforcement_officer"]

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
- The same person can now act at every step. That is fine for a pilot or test; for real use give each role to a different person (*Users → Roles*), and keep `super_admin` for one or two administrators. Escalation needs a higher-ranked role than the acting one, and only `super_admin` can reassign tasks.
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
Copy the backups to your computer with `scp -i ~/.ssh/cbrm -P 2222 spector@36.255.69.107:backups/* ./backups/`, and store **`.env.prod`** (especially `PII_ENCRYPTION_KEY`, `PII_HASH_PEPPER`, `QR_SIGNING_PRIVATE_KEY`) somewhere safe and separate from the data backups (`scp -i ~/.ssh/cbrm -P 2222 spector@36.255.69.107:/opt/dscc/.env.prod .`). Encrypted scheduled backups and a restore drill are planned in P7.3.

## 8. Optional: a real domain and certificate

If you later get a domain pointing at the VM, put a proxy on the VM in front and keep the stack private:
1. In `.env.prod` set `PUBLIC_BASE_URL=https://YOUR.DOMAIN`, `PUBLIC_PORT=8080`, `BIND_HOST=127.0.0.1`, `DJANGO_ALLOWED_HOSTS=YOUR.DOMAIN,localhost,127.0.0.1,backend`, both origin variables to `https://YOUR.DOMAIN`, and `DJANGO_SECURE_SSL_REDIRECT=true`, `DJANGO_SECURE_COOKIES=true`.
2. Run step 5 again (`up -d --build`: the address is compiled into the web app) and open ports 80 and 443 instead of exposing the stack directly.
3. Minimal Caddy (automatic certificates):
```
YOUR.DOMAIN {
    reverse_proxy 127.0.0.1:8080
}
```
For nginx, proxy to `http://127.0.0.1:8080` with `proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto https;` and `client_max_body_size 20m;`.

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
| Registration step fails with 500 / encryption error | `PII_ENCRYPTION_KEY` or `QR_SIGNING_PRIVATE_KEY` in `.env.prod` lost its trailing `=` padding (base64). Restore the exact generated value, then `up -d` to recreate backend, worker and beat |
| Email codes do not arrive | Check the Gmail app password and `EMAIL_MODE=gmail`; `run --rm keycloak-config`, then `logs backend` |

## 10. What is not covered yet

A trusted certificate and renewal (§8), encrypted scheduled backups with a restore drill, monitoring and alerts, a high-availability setup and a replacement for the archived MinIO project are planned in **P7.1/P7.3**. The first deployment is suited to a pilot or demo; read `docs/SECURITY.md` before going live with real personal data.
