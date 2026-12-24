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
browser ── https://spectrumbd.net/erickshaw/... ──► front nginx on the VM (TLS)
                                                      │ strips /erickshaw
                                                      ▼  https://127.0.0.1:8443
                                                   the stack's own nginx
```

One origin: the homepage, both portals, the API, sign-in and files are all reached through port
8443. The front proxy is **`infra/vm/nginx-spectrumbd.conf`**, included inside the existing 443
server block (X10.6; it replaces the two-upstream example this section had). It must use the stack's
**HTTPS** port: the HTTP port redirects without the prefix.

The step-by-step installation is **[`DEPLOY_VM_GUIDE.md`](DEPLOY_VM_GUIDE.md)**.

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
| 25 | the QR codes on the plates and in the PDFs | `OFFICER_BASE_URL` | leave empty: `configure.sh` builds it from the public address and appends `/officer/…` itself |
| 26 | the QR codes on the plates and in the PDFs | `CITIZEN_BASE_URL` | leave empty, as 25 |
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

## 4. Blockers — resolved in X10.6 (2026-12-09)

Tested on a production build behind the prefix with `make up-rehearsal` and `make e2e-prefix`
([report](reports/deploy-rehearsal.md)). The VM itself is not yet tried.

| Blocker (XR-5, X10.3) | Now |
| --- | --- |
| Keycloak under the prefix unproven | citizen and officer sign-in, authenticator and password mail pass |
| homepage URLs doubled the prefix | the defaults follow `PUBLIC_BASE_URL` |
| client redirect URIs | built from `PUBLIC_BASE_URL`, which carries the prefix; `officer-mobile` still unchecked |
| file links under the prefix | signed for the path MinIO sees, then given the prefix (`core/storage.py`) |
| no `FORCE_SCRIPT_NAME` | not needed, as before; but `PUBLIC_BASE_URL` was never passed to the backend, so QR and mail links said `localhost` |
| the Vite base is compiled in | unchanged: a new prefix needs a rebuild |
| `make up-prefix` proves the homepage only | `make up-rehearsal` proves the production build |
| front proxy on the HTTP ports | the shipped file uses 8443 |
| rate limits saw one address | `TRUSTED_PROXY_COUNT=2` |
| the app's HSTS bound the whole domain | hidden by the front proxy |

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

- [x] the homepage, the citizen sign-in and the officer sign-in work under `/erickshaw/`
- [x] the production build with the prefixed base starts
- [x] the API answers under `/erickshaw/api/v1/health/live/`
- [x] a mail's links carry the prefix
- [x] a QR address redirects to the prefixed officer portal
- [ ] the same on the VM (guide step 12)
