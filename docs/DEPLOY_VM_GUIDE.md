# Deploying to `https://spectrumbd.net/erickshaw/` (VM 36.255.69.12)

> **The VM already runs the system at this address, from `/opt/dscc`** (2026-12-09; [`DEPLOY.md`](../DEPLOY.md) has what is there). Use this guide for the details of a step, or to install on another server; on this VM read `/opt/dscc` wherever it says `/opt/dscc-erickshaw`.

> Rehearsed on 2026-12-09 on a copy of the production stack, not on the VM ([report](reports/deploy-rehearsal.md)). A line "**Not rehearsed**" under a step says what could only be checked on the server: go slower there.

## সংক্ষেপে (Bangla summary)

এই গাইড ধরে আপনি নিজ হাতে সিস্টেমটি VM-এ বসাবেন। VM-এ আগে থেকেই nginx ও SSL সার্টিফিকেট আছে, তাই পুরোনো সাইট বদলাবে না; শুধু `/erickshaw/` ঠিকানাটি যোগ হবে। ধাপগুলো: VM প্রস্তুত করা → কোড আনা → `.env.prod` ফাইলে গোপন মান বসানো → বিল্ড ও চালু → nginx-এ একটি লাইন যোগ → লগইন পরীক্ষা → ব্যাকআপ চালু। প্রতিটি ধাপে কী দেখবেন এবং না হলে কী করবেন, তা লেখা আছে। কোনো পাসওয়ার্ড বা কী এই ফাইলে লিখবেন না।

## The layout

```
browser ── https://spectrumbd.net/erickshaw/... ──► nginx on the VM (your certificate)
                                                      │ strips /erickshaw
                                                      ▼  https://127.0.0.1:8443
                                                   the stack's own nginx (docker compose)
                                                      └─ apps, API, sign-in (Keycloak), files
```

The existing site at `https://spectrumbd.net/` is not touched. Nothing new listens on the public address.

## Read this first: this VM already runs a demo of this system

> This section describes a first installation beside the 2026-11-28 demo. Since then this system has itself been installed from a zip in `/opt/dscc` (the note at the top). For that installation use `DEPLOY.md` "A new version", not these first-install steps.

`NEW_DEPLOY.md` (2026-11-28) records an earlier public demo on this VM. This guide installs the new system **beside** it and leaves it as it is.

| | Earlier demo (do not touch) | This installation |
| --- | --- | --- |
| Folder | `/opt/dscc` | `/opt/dscc-erickshaw` |
| Docker project | `dscc-prod` (staging: `dscc-staging`) | **`dscc-erickshaw`** |
| Host ports | 8090, 8453, 28080, 28443 (staging 18025, 18080, 18081, 18090) | 8080, 8443, 8091, 8454, 8030, all on `127.0.0.1` |

**`COMPOSE_PROJECT_NAME=dscc-erickshaw` in `.env.prod` is not optional.** Without it Docker Compose uses the name `dscc-prod` and takes over the earlier demo's containers and database.

## 1. What you need

| | |
| --- | --- |
| SSH | `ssh -J root@36.255.69.114 root@192.168.10.48` (through the jump host; the VM's public address is 36.255.69.12) |
| DNS | `spectrumbd.net` → `36.255.69.12` (already so on 2026-12-09) |
| Certificate | already installed on the VM (SSL.com, for `spectrumbd.net` only, valid until **2027-06-24**) |
| VM size | 4 CPU, 8 GB RAM, 40 GB free disk, internet access |
| Code | a GitHub deploy key (step 4) or the release zip |
| Mail | an SMTP account (for Gmail: an app password) |
| SMS | the CloudXino SMS API key and secret (optional at first) |

Put this in `~/.ssh/config` **on your computer**, then `ssh dscc-vm` is enough:

```
Host dscc-vm
    HostName 192.168.10.48
    User root
    ProxyJump root@36.255.69.114
```

**You should see:** `ssh dscc-vm hostname` prints the VM's name. **If it fails:** try the long command above; check your key is on both hosts.

All commands below run **on the VM**, as root, unless they say otherwise.

## 2. Prepare the VM

**Not rehearsed:** all of step 2 (it needs the VM).

First look; change nothing yet.

```bash
cat /etc/os-release | head -3
nproc; free -h; df -h /
ss -ltnp                       # everything that listens now: write it down
docker --version; docker compose version
docker compose ls -a           # the projects that exist; expect dscc-prod (the earlier demo)
docker ps --format 'table {{.Names}}\t{{.Ports}}' | tee /root/before-docker-ps.txt
# can this VM send mail? (on 2026-11-28 it could not)
timeout 8 bash -c '</dev/tcp/smtp.gmail.com/587' && echo "mail port open" || echo "mail port BLOCKED"
```

**You should see:** Ubuntu 22.04 or 24.04, the sizes of step 1, nginx on 80 and 443. Ports **8080, 8443, 8091, 8454 and 8030 must not appear**. **If one is taken:** pick another number and use it in `.env.prod` (step 5) and, for 8443, in the nginx file (step 3).

**Memory:** this system needs about 8 GB of its own. If `free -h` shows less available, stop the staging stack (`docker compose -p dscc-staging stop`, which keeps its data) or get a larger VM.

**Mail:** if the port is **blocked**, ask the VM provider to allow outbound TCP 587. Until then no sign-up code and no password mail leaves the server; the administrators still sign in with the passwords from `.env.prod`.

Updates, time and swap:

```bash
apt-get update && apt-get -y upgrade
timedatectl set-ntp true && timedatectl          # "System clock synchronized: yes"
swapon --show                                    # empty? then:
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

Docker from Docker's own repository (skip if `docker compose version` already works):

```bash
apt-get install -y ca-certificates curl git
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
apt-get update && apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
docker run --rm hello-world
```

Keep container logs small. **If `/etc/docker/daemon.json` already exists, add the two keys to it instead.** Restarting Docker restarts every container on the VM, **the earlier demo included**: do it at a quiet time, or skip this block.

```bash
test -f /etc/docker/daemon.json || printf '{\n  "log-driver": "json-file",\n  "log-opts": {"max-size": "10m", "max-file": "5"}\n}\n' > /etc/docker/daemon.json
systemctl restart docker
```

Firewall (skip it if `ufw status` or your provider's firewall already protects the VM). **Danger: a wrong rule locks you out.** Add a rule for every port step 2 showed that must stay public, **before** `ufw enable`. Keep your current SSH session open and test a second login afterwards.

```bash
ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp
ufw enable && ufw status
```

## 3. Add `/erickshaw/` to the existing web server

You do this after step 7 is healthy (until then the address would answer 502). Look now:

```bash
nginx -v
nginx -T 2>/dev/null | grep -n -E "configuration file|server_name|listen|ssl_certificate"
```

Find the file that holds `server_name spectrumbd.net` with `listen 443`. Then:

```bash
cp -a /etc/nginx /root/nginx-backup-$(date +%F)
mkdir -p /etc/nginx/snippets
cp /opt/dscc-erickshaw/infra/vm/nginx-spectrumbd.conf /etc/nginx/snippets/dscc-erickshaw.conf
```

Edit that file and add **one line inside** the `server { ... }` block that listens on 443:

```nginx
    include /etc/nginx/snippets/dscc-erickshaw.conf;
```

```bash
nginx -t && systemctl reload nginx
curl -sS -o /dev/null -w "%{http_code}\n" https://spectrumbd.net/               # as before
curl -sS -o /dev/null -w "%{http_code}\n" https://spectrumbd.net/erickshaw/     # 200
```

**If `nginx -t` fails:** remove the line, run `nginx -t` again, and read the message. **To undo everything:** remove the line and reload.

<details><summary>If the VM ran Apache instead of nginx</summary>

Enable `proxy proxy_http ssl headers rewrite`, and inside the `<VirtualHost *:443>`:

```apache
SSLProxyEngine on
SSLProxyVerify none
SSLProxyCheckPeerName off
SSLProxyCheckPeerCN off
ProxyPreserveHost on
<Location /erickshaw/>
    ProxyPass https://127.0.0.1:8443/
    ProxyPassReverse /
    RequestHeader set X-Forwarded-Proto https
    RequestHeader set X-Forwarded-Port 443
    Header unset Strict-Transport-Security
</Location>
<Location /erickshaw/auth/admin/>
    Require all denied
</Location>
```

Not rehearsed: the VM answers with nginx.
</details>

## 4. Get the code

**Not rehearsed:** the deploy key and the clone (the build from the zip was rehearsed).

A read-only deploy key, so no personal password lives on the server:

```bash
ssh-keygen -t ed25519 -N "" -f /root/.ssh/dscc_deploy
cat /root/.ssh/dscc_deploy.pub
```

In GitHub: the repository → Settings → Deploy keys → Add deploy key, paste that line, **leave "write access" off**.

```bash
GIT_SSH_COMMAND="ssh -i /root/.ssh/dscc_deploy" git clone git@github.com:shiblyahmed28/dscc-erickshaw.git /opt/dscc-erickshaw
cd /opt/dscc-erickshaw
git config core.sshCommand "ssh -i /root/.ssh/dscc_deploy"
git checkout <tag>          # the newest release tag: `git tag --sort=-creatordate | head`
```

**You should see:** `HEAD is now at ...`. **If "Permission denied (publickey)":** the key is not added, or was added to another repository.

## 5. Create `.env.prod`

```bash
cd /opt/dscc-erickshaw
cp .env.prod.example .env.prod && chmod 600 .env.prod
infra/scripts/gen-secrets.sh          # paste each line over the empty one in .env.prod
nano .env.prod
```

Set these values (secrets and passwords: your own; never send them to anyone):

```bash
# keeps this installation apart from the earlier demo (see "Read this first")
COMPOSE_PROJECT_NAME=dscc-erickshaw
IMAGE_TAG=erickshaw
PUBLIC_BASE_URL=https://spectrumbd.net/erickshaw
PUBLIC_BASE_PATH=/erickshaw
CITIZEN_BASE_URL=
OFFICER_BASE_URL=
BIND_HOST=127.0.0.1
PUBLIC_PORT=8080
PUBLIC_HTTPS_PORT=8443
OFFICER_PORT=8091
OFFICER_HTTPS_PORT=8454
TRUSTED_PROXY_COUNT=2
DJANGO_ALLOWED_HOSTS=spectrumbd.net,backend,localhost
DJANGO_SECURE_SSL_REDIRECT=true
DJANGO_SECURE_COOKIES=true
DJANGO_CSRF_TRUSTED_ORIGINS=https://spectrumbd.net
DJANGO_CORS_ALLOWED_ORIGINS=https://spectrumbd.net
# extra administrators on every start; empty = none (unset = two addresses built into the compose file)
SEED_ADMIN_EMAILS=
```

Mail (`EMAIL_MODE=gmail`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`), the administrators (`BOOTSTRAP_ADMIN_EMAIL` and password, `SUPER_ADMIN_*`, optionally `DSCC_ADMIN_*`, `POLICE_ADMIN_*`; 12+ characters), and for a demonstration without a payment gateway and without SMS:

```bash
PAYMENT_MODE=mock
PAYMENT_ALLOW_MOCK=true
SMS_PROVIDER=mock
SMS_ALLOW_MOCK=true
```

The mock NID portal (invented records only; it answers the "Verify NID" button until a real NID service exists). The three `NIDMOCK_*` secrets come from `gen-secrets.sh`:

```bash
COMPOSE_PROFILES=nidmock
NID_VERIFY_PROVIDER=mock
```

**Now copy `.env.prod` to a safe place off the server** (a password manager). Losing `PII_ENCRYPTION_KEY` or `PII_HASH_PEPPER` makes every stored NID unreadable.

## 6. Certificate

It is already installed; nothing to copy. Check it:

```bash
echo | openssl s_client -connect spectrumbd.net:443 -servername spectrumbd.net 2>/dev/null | grep "Verify return code"
echo | openssl s_client -connect spectrumbd.net:443 -servername spectrumbd.net 2>/dev/null | openssl x509 -noout -enddate
```

**You should see:** `Verify return code: 0 (ok)`. **Put a reminder in your calendar for 2027-05-24** to renew. If you ever install a new one: the certificate file must hold your certificate **followed by** the issuer's intermediate (`cat spectrumbd.crt intermediate.crt > fullchain.pem`), and the key file must be `chmod 600`.

## 7. Build and start

First, make sure Docker Compose uses the new name:

```bash
cd /opt/dscc-erickshaw
docker compose --env-file .env.prod -f docker-compose.prod.yml config | grep "^name:"
```

**You must see `name: dscc-erickshaw`.** Anything else: stop, and fix `COMPOSE_PROJECT_NAME` in `.env.prod`.

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build      # 20 to 30 minutes the first time
docker compose --env-file .env.prod -f docker-compose.prod.yml ps -a
```

**You should see:** long-running services `healthy`; `migrate`, `seed`, `minio-init`, `keycloak-config`, `bootstrap-admin`, `seed-admins` `Exited (0)`.

```bash
curl -ksS https://127.0.0.1:8443/healthz; echo
curl -ksS -H "Host: spectrumbd.net" https://127.0.0.1:8443/api/v1/health/live/; echo
```

**If a service is not healthy:** `docker compose --env-file .env.prod -f docker-compose.prod.yml logs --tail 80 <service>`. A backend that stops at once names the missing setting in its last line.

If you switch the mock on **later**, on a server that already has data, first run `up -d` again and create its database once:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec db sh /docker-entrypoint-initdb.d/02-nidmock.sh
```

Load the mock NID records (about 300 invented people) and give its portal a login:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec nidmock python manage.py seed_records
docker compose --env-file .env.prod -f docker-compose.prod.yml exec nidmock python manage.py createsuperuser
```

The portal is not on the internet. From your computer: `ssh -L 8030:127.0.0.1:8030 dscc-vm`, then open `http://localhost:8030/`.

Now do **step 3**. Then start on boot (**not rehearsed:** the unit was only syntax-checked):

```bash
cp infra/vm/dscc-erickshaw.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now dscc-erickshaw && systemctl status dscc-erickshaw --no-pager
```

## 8. Sign-in server (Keycloak)

**Not rehearsed:** the admin console.

The `keycloak-config` service has already set the realm, the portal addresses and the mail server from `.env.prod`; it runs again on every `up`.

To look at it: put your own public address in the `allow` line of `/etc/nginx/snippets/dscc-erickshaw.conf`, `nginx -t && systemctl reload nginx`, open `https://spectrumbd.net/erickshaw/auth/admin/`, sign in as `admin` with `KC_BOOTSTRAP_ADMIN_PASSWORD`. In realm `dscc` → Clients, `officer-portal`, `officer-long`, `citizen-portal` and `field-app` must list `https://spectrumbd.net/erickshaw/...` redirect addresses. **Then comment the `allow` line again and reload.**

## 9. First sign-ins

1. Open `https://spectrumbd.net/erickshaw/officer/` and sign in as the super admin.
2. Set a new password, then scan the QR code with an authenticator app (Google Authenticator, Aegis).
3. Administration → Users: make the real administrators and staff. Each gets a mail to set a password.

**If the mail does not arrive:** `docker compose … logs keycloak backend | grep -i -E "mail|smtp"`.

## 10. Demonstration data (optional)

Invented people and vehicles. **Not on a server with real records.**

In `.env.prod`: `ALLOW_DEMO_SEED=true`, `DEMO_STAFF_PASSWORD=` (12+ characters). Then:

```bash
mkdir -p backups && chown 1000 backups
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d
docker compose --env-file .env.prod -f docker-compose.prod.yml --profile demo run --rm demo-seed     # about 10 minutes
cat backups/demo-sheet.md
```

**Leave `ALLOW_DEMO_SEED=true` as long as the demo records stay.** It is also what stops a real SMS gateway from texting the invented numbers (`013000…`), which may belong to real people.

## 11. SMS

**Not rehearsed:** needs your gateway key.

In `.env.prod`: `SMS_PROVIDER=cloudxino`, `SMS_API_KEY=`, `SMS_API_SECRET=`, `SMS_ALLOW_MOCK=false`. Type the key and the secret only into this file.

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python manage.py sms_test 01XXXXXXXXX
```

**You should see:** the text on your phone. **If not:** officer portal → SMS log shows the gateway's answer.

## 12. Smoke test

The sign-up, upload and phone-scan lines are **not rehearsed**; the others passed in the rehearsal.

- [ ] `https://spectrumbd.net/` still shows the old site
- [ ] the earlier demo still answers, and `docker ps` shows its containers as in `/root/before-docker-ps.txt`
- [ ] `https://spectrumbd.net/erickshaw/` shows the homepage, Bangla and English
- [ ] citizen: sign up with the one-time code, sign in, sign out
- [ ] officer: sign in with password and authenticator
- [ ] upload a document in an application and open it again
- [ ] download a PDF (a receipt or the Blue Book)
- [ ] scan a plate's QR with a phone: it opens under `/erickshaw/officer/`
- [ ] an e-mail arrives and its links start with `https://spectrumbd.net/erickshaw/`
- [ ] `https://spectrumbd.net/erickshaw/auth/admin/` answers 403

## 13. Backups, logs, disk

```bash
/opt/dscc-erickshaw/scripts/vm/backup.sh
(crontab -l 2>/dev/null; echo '30 2 * * * /opt/dscc-erickshaw/scripts/vm/backup.sh >> /var/log/dscc-backup.log 2>&1') | crontab -
```

**Copy backups off the VM** now and then, from your computer: `rsync -a dscc-vm:/opt/dscc-erickshaw/backups/vm/ ./dscc-backups/`.

Test a restore once, **before** real data arrives: `scripts/vm/restore.sh backups/vm/<date>` (it asks for `yes`).

| To see | Command (in `/opt/dscc-erickshaw`) |
| --- | --- |
| status | `docker compose --env-file .env.prod -f docker-compose.prod.yml ps` |
| logs | `docker compose --env-file .env.prod -f docker-compose.prod.yml logs -f --tail 100 backend` |
| the front proxy | `tail -f /var/log/nginx/error.log` |
| disk | `df -h /; docker system df` |
| old build layers | `docker builder prune` (never `docker system prune --volumes`: it can delete the databases) |

## 14. A new version

**Not rehearsed:** there is no newer version yet.

```bash
cd /opt/dscc-erickshaw
scripts/vm/backup.sh
git fetch --tags && git checkout <new tag>
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
# existing roles get the pages and actions added since the last version
docker compose --env-file .env.prod -f docker-compose.prod.yml exec backend python manage.py seed_roles --add-missing
```

**An installation made from a zip** (no `.git` folder, such as `/opt/dscc`) cannot use `git`: follow `DEPLOY.md` "A new version" instead.

Read `CHANGELOG.md` for new lines in `.env.prod.example`. **To go back:** `git checkout <old tag>`, restore the backup you just made (the database may have been changed by the new version), then `up -d --build`.

## 15. When something is wrong

| You see | Likely cause | Do |
| --- | --- | --- |
| 502 under `/erickshaw/` | the stack is down or on another port | `ps`; the port in `proxy_pass` must equal `PUBLIC_HTTPS_PORT` |
| redirect loop, or the address loses `/erickshaw` | nginx proxies to the stack's HTTP port | use the HTTPS port |
| "Invalid parameter: redirect_uri" | `PUBLIC_BASE_URL` wrong when Keycloak was configured | fix it, `up -d --build` |
| sign-in succeeds, then 401 everywhere | the issuer differs from `PUBLIC_BASE_URL/auth` | same as above |
| blank page, "mixed content" in the console | an `http://` address in `.env.prod` | use `https://`, rebuild |
| "CSRF failed" | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://spectrumbd.net` |
| "Bad Request (400)" | `DJANGO_ALLOWED_HOSTS` | add `spectrumbd.net` |
| a file download says "SignatureDoesNotMatch" | the proxy changes the file path or host | keep the `Host` header and the snippet as shipped |
| 413 on upload | the existing server block limits the size | the snippet sets 210m: check it is included |
| certificate error on Android only | the intermediate certificate is missing | step 6 |
| a container restarts again and again | usually a missing setting or too little memory | its logs; `free -h` |
| out of disk | build cache or backups | `docker builder prune`, remove old backups |

## 16. Security for a server on the internet

- Change every default; every secret comes from `gen-secrets.sh`.
- Never publish the database, MinIO's console, Mailpit or the mock NID portal. This stack publishes only to `127.0.0.1`.
- The mock NID portal is for the demonstration. Before real citizens use the system, remove `COMPOSE_PROFILES=nidmock`, set `NID_VERIFY_PROVIDER=off` and run `up -d`.
- `DEBUG` is off in the production compose file; keep it so.
- The police setting that lets one officer inspect **and** countersign (a demo aid) must be off.
- If the SMS key was ever pasted into a chat or a mail, make a new one in the CloudXino portal first.
- You log in as `root` through a jump host. Use SSH keys; turn password login off (`PasswordAuthentication no`) only after a key login has worked in a second window.

## DSCC Ride on the VM (RD1.3)

`DEPLOY.md` §28: the secret, the service `ride-rt`, the nginx block `/erickshaw/ride/ws/` (in `infra/vm/nginx-spectrumbd.conf`) and the optional routing server.
