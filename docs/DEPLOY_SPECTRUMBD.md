# Deploying under `https://spectrumbd.net/erickshaw/` (H1)

The production site lives at `https://spectrumbd.net/erickshaw/`:

| Path | What it serves |
| --- | --- |
| `/erickshaw/` | the **public homepage** (H1) |
| `/erickshaw/citizen/` | the citizen portal |
| `/erickshaw/officer/` | the officer portal |
| `/erickshaw/api/v1/` | the REST API |
| `/erickshaw/auth/` | Keycloak |

This document describes what has to change, what has already been done, and what is still open.
**Nothing here touches the VM**: DNS and the certificate are the human's job; the proxy example and
the settings are for the deployment.

---

## 1. The shape of the deployment

```
browser
  │  https://spectrumbd.net/erickshaw/...
  ▼
front nginx on the VM (terminates TLS)          ← the human's proxy
  │  /erickshaw/          → http://127.0.0.1:8080/
  │  /erickshaw/officer/  → http://127.0.0.1:8090/officer/
  ▼
the dscc stack (docker compose)
```

**The prefix is stripped by the front proxy.** The stack's own nginx always answers at `/`
internally, so the homepage's files and the apps' routes need no prefix of their own — only the
**URLs the browser sees** need it. That is what `HOME_BASE_PATH` and the two portal URLs are for.

### 1.1 The front-proxy example

The stack's own nginx redirects every **plain HTTP** request to `https://$host:<port>$request_uri`
— without the prefix, which the front proxy has already stripped. So the front proxy must talk to
the stack's **HTTPS** ports, never to its HTTP ones (X10.3 audit). On the VM the front proxy owns 80
and 443, so the stack publishes its HTTPS ports on the loopback only, in `.env`:

```bash
BIND_HOST=127.0.0.1
PUBLIC_PORT=8080          # plain HTTP, only for the health check
PUBLIC_HTTPS_PORT=8443    # the citizen origin (and the homepage, the API, Keycloak)
OFFICER_PORT=8090
OFFICER_HTTPS_PORT=8453   # the officer origin
```

The stack's certificate is self-signed; on the loopback the front proxy does not check it.

```nginx
# /etc/nginx/conf.d/spectrumbd.conf on the VM
map $http_upgrade $connection_upgrade {
  default upgrade;
  ''      close;
}

upstream dscc_citizen { server 127.0.0.1:8443; }
upstream dscc_officer { server 127.0.0.1:8453; }

server {
  listen 80;
  server_name spectrumbd.net;
  return 301 https://spectrumbd.net$request_uri;
}

server {
  listen 443 ssl http2;
  server_name spectrumbd.net;

  # the certificate is the human's (Let's Encrypt or the same self-signed one the stack makes)
  ssl_certificate     /etc/letsencrypt/live/spectrumbd.net/fullchain.pem;
  ssl_certificate_key /etc/letsencrypt/live/spectrumbd.net/privkey.pem;
  ssl_protocols TLSv1.2 TLSv1.3;

  # a manufacturer uploads a ZIP of chassis pictures: the app's own limit is 210 MB
  client_max_body_size 210m;

  add_header X-Content-Type-Options nosniff always;
  add_header Referrer-Policy strict-origin-when-cross-origin always;

  # the officer portal has its own origin inside the stack
  location /erickshaw/officer/ {
    proxy_pass https://dscc_officer/officer/;
    proxy_ssl_verify off;   # the stack's own self-signed certificate, on the loopback
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;   # the Vite/Keycloak websocket
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Port 443;
    proxy_read_timeout 300s;
  }

  # everything else under the prefix: the homepage, the citizen portal, the API and Keycloak.
  # The prefix is **stripped**: the stack answers at "/".
  location /erickshaw/ {
    proxy_pass https://dscc_citizen/;
    proxy_ssl_verify off;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Port 443;
    proxy_read_timeout 300s;
  }

  location / {
    return 404;
  }
}
```

> **Note on the officer portal.** The stack's officer origin already serves `/officer/` on port 8090.
> If the officer portal is published on its own public port instead, drop the first `location`
> block and let the stack's own redirect send the browser there.

---

## 2. Every place the prefix matters

Each row is a setting that **must** carry the prefix in production. The development default is
unchanged, so a local `docker compose up` needs none of them.

| # | Where | Setting | Production value |
| --- | --- | --- | --- |
| 1 | the homepage's runtime config | `HOME_BASE_PATH` | `/erickshaw/` |
| 2 | the homepage's runtime config | `HOME_CITIZEN_URL` | `https://spectrumbd.net/erickshaw/citizen/` |
| 3 | the homepage's runtime config | `HOME_OFFICER_URL` | `https://spectrumbd.net/erickshaw/officer/` |
| 4 | the front proxy | the `location` blocks | see §1.1 |
| 5 | the citizen app's build | Vite `base` | `/erickshaw/citizen/` |
| 6 | the officer app's build | Vite `base` | `/erickshaw/officer/` |
| 7 | the field app's build | Vite `base` | `/erickshaw/field/` |
| 8 | both apps' build | `VITE_API_BASE` | `/erickshaw/api/v1` |
| 9 | both apps' build | `VITE_KEYCLOAK_URL` | `https://spectrumbd.net/erickshaw/auth` |
| 10 | Django | `FORCE_SCRIPT_NAME` | not set (not needed behind a stripping proxy, §4 item 4) |
| 11 | Django | `USE_X_FORWARDED_HOST` | `True` |
| 12 | Django | `SECURE_PROXY_SSL_HEADER` | `("HTTP_X_FORWARDED_PROTO", "https")` |
| 13 | Django | `ALLOWED_HOSTS` | `spectrumbd.net` |
| 14 | Django | `CSRF_TRUSTED_ORIGINS` | `https://spectrumbd.net` |
| 15 | Django | `CORS_ALLOWED_ORIGINS` | `https://spectrumbd.net` |
| 16 | Django | the cookie `Path` | not set (the API uses bearer tokens; §4 item 4) |
| 17 | Django | the session cookie `Secure` | `True` |
| 18 | Keycloak | `KC_HOSTNAME` | `spectrumbd.net` |
| 19 | Keycloak | `KC_HTTP_RELATIVE_PATH` | `/auth` (the proxy strips `/erickshaw`; `KC_HOSTNAME` then carries `/erickshaw/auth`, §4 item 1) |
| 20 | Keycloak | the proxy headers | `KC_PROXY_HEADERS=xforwarded` |
| 21 | Keycloak | the client's redirect URIs | `https://spectrumbd.net/erickshaw/citizen/auth/callback` and the officer's |
| 22 | Keycloak | the clients' web origins | `https://spectrumbd.net/erickshaw/citizen` and `https://spectrumbd.net/erickshaw/officer` |
| 23 | Django | `KEYCLOAK_PUBLIC_URL` | `https://spectrumbd.net/erickshaw/auth` |
| 24 | Django | the issuer the backend checks | `https://spectrumbd.net/erickshaw/auth/realms/dscc` |
| 25 | the QR codes on the plates and in the PDFs | `OFFICER_BASE_URL` | `https://spectrumbd.net/erickshaw/officer` |
| 26 | the QR codes on the plates and in the PDFs | `CITIZEN_BASE_URL` | `https://spectrumbd.net/erickshaw/citizen` |
| 27 | the e-mails | the public base URL | `https://spectrumbd.net/erickshaw` |
| 28 | MinIO | the public URL | `https://spectrumbd.net/erickshaw/<bucket>` |

### 2.1 The clients that need the new redirect URIs

Every client of the realm must be updated, or the sign-in ends in an error at the callback:

| Client | Redirect URI | Web origin |
| --- | --- | --- |
| `citizen-portal` | `https://spectrumbd.net/erickshaw/citizen/auth/callback` | `https://spectrumbd.net/erickshaw/citizen` |
| `officer-portal` | `https://spectrumbd.net/erickshaw/officer/auth/callback` | `https://spectrumbd.net/erickshaw/officer` |
| `officer-long` | the same, plus the long-lived variant | as above |
| `field-app` | `https://spectrumbd.net/erickshaw/field/auth/callback` | `https://spectrumbd.net/erickshaw/field` |
| `officer-mobile` | its own scheme(s) — unchanged | unchanged |

The Keycloak client configuration lives in `infra/keycloak/configure.sh`; the redirect URIs there
are built from the public URL, so setting `PUBLIC_BASE_URL` (row 23/27) and the relative path is
usually enough.

---

## 3. The local prefix simulation

The prefix can be tested **before the VM is touched**. A small front nginx strips the prefix and
forwards to the stack's two origins.

**One command** (this is `make up-prefix`):

```bash
make up-prefix
# the prefix proxy is up: http://localhost:8088/erickshaw/
```

It runs the stack (`docker compose up -d`) and then:

```bash
docker run -d --name dscc-prefix --network host \
  -e PREFIX_PROXY_PORT=8088 -e CITIZEN_PORT=<citizen port> -e OFFICER_PORT=<officer port> \
  -v "$PWD/infra/nginx/prefix-proxy.conf:/etc/nginx/templates/default.conf.template:ro" \
  nginx:1.27-alpine
```

The file is a template (X10.2): `make up-prefix` takes the two portal ports from `.env`, and
`PREFIX_PROXY_PORT=9088 make up-prefix` moves the proxy itself. The addresses in this document use
the default ports.

**Why `--network host`:** the stack publishes its two origins on `127.0.0.1` (the `BIND_HOST`
default in `.env`), so the published port listens on the **loopback of the host only**. A proxy
container on the bridge network reaches `host.docker.internal` — the host's gateway address — and
the connection is refused. On the host network the proxy reaches `127.0.0.1:8080` directly. (The
proxy therefore listens on `8088` on the host, not on `80`.)

`infra/nginx/prefix-proxy.conf`, with the default ports filled in:

```nginx
server {
  listen 8088;
  client_max_body_size 210m;

  location /erickshaw/officer/ {
    proxy_pass http://127.0.0.1:8090/officer/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto http;
    proxy_set_header X-Forwarded-Host $host;
  }

  location /erickshaw/ {
    proxy_pass http://127.0.0.1:8080/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto http;
    proxy_set_header X-Forwarded-Host $host;
  }

  location / { return 404; }
}
```

The stack itself is told about the prefix:

```bash
# in .env
HOME_BASE_PATH=/erickshaw/
HOME_CITIZEN_URL=http://localhost:8088/erickshaw/citizen/
HOME_OFFICER_URL=http://localhost:8088/erickshaw/officer/
PUBLIC_BASE_PATH=/erickshaw
```

`PUBLIC_BASE_PATH` is the **build** variable (`VITE_BASE_PATH`), so the apps must be rebuilt for
the prefix: `docker compose build frontend && docker compose up -d frontend`.

Then open `http://localhost:8088/erickshaw/` and check:

- the homepage's links carry the prefix (they are relative, so they resolve under any prefix);
- the citizen sign-in completes and returns to the prefixed URL;
- the officer sign-in completes and returns to the prefixed URL.

Stop the proxy with `make down-prefix`.

> **What the simulation does not prove.** The Keycloak redirect URIs, the CORS and the CSRF
> settings are read at the start of the processes, so they need the same values in the simulation.
> The simulation proves the **routing**; the VM proves the rest.

---

## 4. Blockers

Reviewed in XR-5 (2026-12-07) against the code; the earlier text said "none", which was wrong. The
homepage itself is complete and works at `/` and under `/erickshaw/` (relative links). The rest is
**not proven**: nothing in this repository has been run behind the prefix with a real login.

1. **Keycloak under the prefix is unproven.** `docker-compose.prod.yml` sets
   `KC_HTTP_RELATIVE_PATH=/auth` and `KC_HOSTNAME=${PUBLIC_BASE_URL}/auth`, and the bundle gets
   `VITE_KEYCLOAK_URL=${PUBLIC_BASE_URL}/auth`. Behind a prefix-stripping proxy this works only if
   `PUBLIC_BASE_URL` itself carries the prefix (`https://spectrumbd.net/erickshaw`). Then the
   `HOME_CITIZEN_URL` / `HOME_OFFICER_URL` defaults (`${PUBLIC_BASE_URL}/erickshaw/...`) **double the
   prefix**: set both explicitly in `.env`. Try one login under the prefix before trusting it.
2. **Keycloak client redirect URIs.** `infra/keycloak/configure.sh` builds them as
   `$ORIGIN/<app>/*` from `CITIZEN_BASE_URL` / `OFFICER_BASE_URL`. They carry the prefix only if those
   two variables do (`https://spectrumbd.net/erickshaw`). The `officer-mobile` client is not touched by
   that loop and was not checked.
3. **MinIO public URL.** `S3_PUBLIC_ENDPOINT=${PUBLIC_BASE_URL}` has no separate prefix hook; the
   presigned links work only if `PUBLIC_BASE_URL` carries the prefix and the proxy forwards it.
4. **Django has no `FORCE_SCRIPT_NAME` or cookie `Path` setting, and none is needed** while the front
   proxy strips the prefix: every absolute URL the backend writes (QR, e-mail, PDF) comes from
   `PUBLIC_BASE_URL`, `CITIZEN_BASE_URL` and `OFFICER_BASE_URL`, so the prefix must be inside those
   values. (Earlier versions of this file said otherwise.)
5. **The Vite `base` is compiled into the bundle** (`VITE_BASE_PATH`, from `PUBLIC_BASE_PATH`), and so
   is the API base (`VITE_API_BASE=${PUBLIC_BASE_PATH}/api/v1`, XR-5): a change of the prefix needs a
   **rebuild**, not a restart.
6. **`make up-prefix` proves the homepage only.** The development Vite apps are not built with a
   prefix (the dev compose passes no `VITE_BASE_PATH`) and Keycloak is not proxied there, so the
   login redirects under the prefix can be tested only on a production-style build.
7. **The front proxy must use the stack's HTTPS ports** (X10.3 audit, block A5). The stack 301s plain
   HTTP to `https://$host:<port>$request_uri` without the prefix; an example that proxied to the HTTP
   ports looped the browser out of `/erickshaw/`. §1.1 now proxies to `127.0.0.1:8443` and `:8453`.
   Not yet tried on the VM.

---

## 5. What is already done

- The homepage's files use **relative** links and the base path from `HOME_BASE_PATH`, so the same
  files work at `/` and under `/erickshaw/` — this is what the simulation checks.
- The homepage's runtime configuration is **generated** when the container starts
  (`infra/nginx/10-homepage-config.sh`), so the prefix is a deployment setting, not a code change.
- The stack's own nginx serves the homepage at `/` and keeps `/citizen/`, `/api/`, `/admin/`,
  `/auth/` and the files working exactly as before.
- The `HOME_*` variables exist in `.env.example` and in both compose files, with the development
  defaults unchanged.

---

## 6. The check-list before the VM

- [ ] `python3 scripts/check_homepage_links.py` — no broken link, no missing translation key
- [ ] the local simulation: the homepage, the citizen sign-in and the officer sign-in all work
      under `/erickshaw/`
- [ ] the production build with the prefixed `base` and `VITE_API_BASE` starts
- [ ] Keycloak: the hostname, the relative path and every client's redirect URI and web origin
- [ ] the API answers under `/erickshaw/api/v1/health/live/`
- [ ] an e-mail's links carry the prefix
- [ ] a QR code opens the prefixed officer URL
