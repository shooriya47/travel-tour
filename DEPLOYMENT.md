# Let's Travel & Tours — production deployment plan

> Status update 2026-12-25: the project now supports environment-driven SQLite or PostgreSQL selection,
> environment-driven media paths, configurable canonical base URLs, shared cache configuration, custom
> 400/403/404/429/500 handlers, and package validity database constraints.

This is a provider-neutral release guide for the existing Django application. It does not select a host, alter DNS, change database settings, or deploy the site. The project remains on SQLite locally. Provider choice, production database strategy, and any new server/database dependencies require approval.

## Current assessment

- The project uses Django 6.1.4, Python 3.14.10 in the inspected virtual environment, SQLite, a local-memory cache, and the SMTP backend when `EMAIL_HOST` is set.
- Local installed packages match the Django pin; Pillow is present but is not version-pinned in `requirements.txt`. No production WSGI/ASGI server package is declared. Do not use Django `runserver` in production. Select the application server with the hosting target, then add and pin the dependency as an approved change.
- `STATIC_ROOT` is configured. Production must collect and serve those files outside Django’s development-only static handling. Media uploads are served by Django only in development; production requires durable media storage and a separate origin/server when the host does not serve media itself.
- SQLite is configured by default to a fixed path inside the project directory. A host must provide durable writable storage at that path and preserve it across deploys/restarts. PostgreSQL can be selected with `DJANGO_DATABASE_ENGINE=postgresql` and explicit database variables, but the PostgreSQL driver is not declared until that engine is selected.
- Production settings reject missing secrets, debug mode, wildcard/empty hosts, absent or invalid CSRF origins, missing SMTP, missing shared cache, invalid proxy trust, and mixed TLS/SSL email configuration. Proxy trust is off by default. HSTS defaults to disabled until the approved domain explicitly sets a policy. The CSP blocks inline JavaScript but continues to allow inline styles and HTTPS images for compatibility.
- The project-root `backup_database.py` is the repaired SQLite online backup utility. It resolves the configured
  Django database, uses SQLite's backup API, creates unique filenames, verifies integrity, writes a SHA-256
  sidecar and can run a disposable restore check. `travel_config/backup_database.py` is a compatibility wrapper.
  Database backups must be copied off-host and restored periodically.
- `robots.txt`, sitemap, canonical URLs, Open Graph/Twitter metadata, and TravelAgency/breadcrumb JSON-LD are
  implemented. Production defaults to `https://www.letstravels.com`; local development leaves the base URL
  unset and builds URLs from the local request host.

## Environment contract

Set values in the hosting platform’s secret/environment manager. Do not copy real credentials into source control, tickets, logs, or this document. `.env.example` already exists and is not replaced here.

| Variable | Production requirement / purpose |
|---|---|
| `DJANGO_ENV` | `production` |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | Unique, long random Django signing key; secret-store only |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames without scheme/path; no wildcard |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Comma-separated HTTPS origins matching allowed hostnames |
| `DJANGO_ADMIN_URL` | Optional non-default admin path; keep confidential operationally, but it is not a substitute for authentication |
| `DJANGO_SITE_BASE_URL` | Public HTTPS origin used for canonical, sitemap and social metadata; production defaults to `https://www.letstravels.com` |
| `DJANGO_DATABASE_ENGINE` | `sqlite` (default) or `postgresql` |
| `DJANGO_DATABASE_NAME` | SQLite file override or PostgreSQL database name |
| `DJANGO_DATABASE_USER`, `DJANGO_DATABASE_PASSWORD`, `DJANGO_DATABASE_HOST`, `DJANGO_DATABASE_PORT` | PostgreSQL connection values |
| `DJANGO_MEDIA_ROOT`, `DJANGO_MEDIA_URL` | Durable media directory and public media URL |
| `DJANGO_SECURE_SSL_REDIRECT` | Defaults to true; disable only when the approved edge enforces HTTPS reliably |
| `DJANGO_SECURE_HSTS_SECONDS` | Defaults to `0` until the domain is HTTPS-ready and policy owners approve it |
| `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` | Defaults to false |
| `DJANGO_SECURE_HSTS_PRELOAD` | Defaults to false |
| `DJANGO_TRUST_PROXY_SSL_HEADER` | Defaults false; enable only behind a controlled TLS proxy |
| `DJANGO_TRUSTED_PROXY_CIDRS` | Exact trusted proxy peer CIDRs required when proxy SSL header trust is enabled |
| `EMAIL_HOST`, `EMAIL_PORT` | Production SMTP server and port; `EMAIL_PORT` defaults to 587 |
| `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | Select one SMTP transport mode; both cannot be true |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | SMTP credentials, secret-store only |
| `DEFAULT_FROM_EMAIL` | Sender address that the SMTP provider must verify/authorize; defaults to `Let's Travel & Tours <info@letstravels.com>` |
| `ENQUIRY_NOTIFICATION_EMAIL` | Staff mailbox for enquiry notifications; defaults to `info@letstravels.com` |

Production requires `DJANGO_CACHE_BACKEND` and rejects the local-memory cache fallback.
For single-host staging without Redis, use Django's `django.core.cache.backends.db.DatabaseCache`,
set `DJANGO_CACHE_LOCATION=django_cache`, and run `python manage.py createcachetable django_cache`.
Redis or another shared backend may be used when its package and connection settings are approved and pinned.

## Hosting options to compare

Prices below are USD list prices observed 2026-12-22; they exclude tax, storage/media, backups, email, traffic overages, domain, and possibly database costs. Recheck before purchase.

| Option | Current listed entry point | Trade-offs for this project |
|---|---:|---|
| Render managed web service | Free tier has constraints; paid service compute starts at $7/month, with workspace fees depending on plan | Less server administration and built-in TLS/deploy flow. Confirm persistent disk availability/cost and attach it at the configured SQLite path; persistent storage can constrain horizontal scaling. PostgreSQL or shared cache adds cost. [Render pricing](https://render.com/pricing) |
| DigitalOcean App Platform | Shared 512 MiB service from $5/month; 1 GiB fixed from $10/month; 1 GiB scalable from $12/month | Managed app workflow; paid service required. Development DB is listed at $7/month per 512 MiB, but it is not a production database recommendation. Confirm persistent disk support for SQLite; managed PostgreSQL is a separate cost. [App Platform pricing](https://docs.digitalocean.com/products/app-platform/details/pricing/) |
| AWS Lightsail Linux VM | Public IPv4 Nano 0.5 GB is listed at $5/month; 1 GB at $7/month; 2 GB at $12/month | VM gives control over durable disk, SQLite path, process server, TLS proxy, firewall, backups and monitoring, but the owner operates and patches the OS and web stack. 0.5 GB may be too constrained for the app plus deployment tasks. [Lightsail bundles](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html) |

No option is selected. Confirm region/latency, persistent storage, backup retention, support, account ownership, data-residency needs, cost ceiling, and operational responsibility before choosing.

## SQLite or PostgreSQL

SQLite can be reasonable for a small, single-instance enquiry/catalogue website when the database file is on durable local storage, the application and database are on the same host, write concurrency stays modest, and tested backups/restores exist. It is a poor match for ephemeral containers, shared network filesystems, multiple app instances writing the same file, or an availability target requiring managed failover. Django recommends PostgreSQL for production use generally and notes that SQLite differs from server databases; using the production engine in staging reduces engine surprises. [Django install/database guidance](https://docs.djangoproject.com/en/6.1/faq/install/)

Keep SQLite for local development. For production, either approve a single-node persistent SQLite design with explicit RPO/RTO and restore drills, or separately approve a PostgreSQL migration project. Do not switch engines or run migrations as part of this preparation phase.

## Release procedure

1. Approve the hosting platform, data region, durable database/storage design, shared cache, application server, SMTP provider, monitoring, and monthly cost cap.
2. Create a staging environment with synthetic data. Use secret-manager variables, never the live `.env` file. Confirm staged mail delivery is sandboxed or routed to an internal test mailbox.
3. Build a clean environment from pinned dependencies. The current requirements file pins Django but not Pillow and does not declare a production app server; resolve and approve dependency pins/server choice before a production build. Do not install a new provider/server package without approval.
4. Run `python manage.py check` and `python manage.py check --deploy` with the staged production environment. Keep `DEBUG=False`; verify host, HTTPS, HSTS, cookies, CSRF, SMTP, proxy configuration, and CSP against the real edge.
5. Verify the staging application uses its staging database, not the current development DB. Take a pre-release database backup with `python backup_database.py --verify-restore` or `python manage.py backup_db --verify-restore`, and verify `PRAGMA integrity_check` and the SHA-256 sidecar.
6. Collect static files in the build/release environment with `python manage.py collectstatic --noinput`; ensure `STATIC_ROOT` is served by the chosen web server/static service. Confirm hashed/versioned deployment behavior and every logo, CSS, JS, favicon and image URL.
7. Apply approved migrations only to staging first, review SQL and data effects, and verify rollback/forward recovery. Production migrations require separate release approval and backup verification.
8. Deploy application code to staging; smoke-test every public route and form using only the staging DB and test mail sink. Verify custom 404/429/500 responses, admin login, rate limiting, security headers, and emails.
9. Run accessibility and browser checks at mobile/tablet/desktop sizes. Check keyboard-only navigation, focus, contrast, forms without JavaScript, reduced motion, and screen-reader labels.
10. Complete the SEO launch items below and verify domain/canonical behavior after the hostname is approved.
11. Schedule recurring off-host backups, retention, monitoring, and a restore rehearsal. Decide maintenance window and rollback owner.
12. Only after these gates are signed off, prepare the production release. This document does not authorize deployment or DNS changes.

## Static files, media, and assets

- Run `collectstatic` into `STATIC_ROOT` and serve it via the platform’s supported static service or a web server; never depend on `runserver` for production assets.
- Confirm cache headers and immutable/versioned filenames before long-lived browser caching. Current middleware adds only a one-day static cache header when Django itself returns a successful `/static/` response; it does not configure a production static server.
- Catalog destinations, packages and country flags use validated `ImageField` uploads plus licensed source metadata. Configure a durable `DJANGO_MEDIA_ROOT` and serve `DJANGO_MEDIA_URL` through an approved web server or object-storage/CDN integration. Production Django debug serving must remain disabled. Back up media separately and never treat uploaded files as executable content.
- Review HTTPS external image hosts and Google Fonts availability/CSP. Consider local, licensed fonts/images to reduce third-party dependency, but only after content licensing and design approval.

## Email, logging, error monitoring, and health checks

- SMTP is mandatory in production settings and disabled when `EMAIL_HOST` is blank in local development.
  Staff notifications go to `ENQUIRY_NOTIFICATION_EMAIL`; a customer receives a branded receipt only when
  an email address was supplied. Both messages acknowledge an enquiry and do not confirm a booking.
  Confirm authenticated sending, sender authorization, recipient delivery, and bounce handling before launch.
  Keep SMTP credentials in the provider secret store. `.env.example` contains no provider host or credentials;
  production startup intentionally fails until real provider settings are supplied.
- The official contact address is `info@letstravels.com`. It is configured as the default sender and enquiry
  notification recipient, but this code/configuration does not prove that the mailbox exists or can send.
  `bookings@letstravels.com`, `sales@letstravels.com`, and `support@letstravels.com` are optional alias
  suggestions only; provision and test them with the email provider before advertising or using them.
- The domain owner/provider must supply the actual DNS values. Configure the provider's MX records for
  inbound mail; publish the provider-authorized SPF policy as a single SPF TXT record; enable DKIM and publish
  the exact selector TXT/CNAME records it supplies; and publish a DMARC TXT policy at `_dmarc` after deciding
  reporting destinations and enforcement. Do not copy guessed hostnames, IPs, `include` values, selectors,
  or keys: the required records vary by provider. Test DNS propagation and authenticated delivery with the
  provider before considering domain email operational.
- Logging currently goes to the console. Forward application and web-server logs to the chosen host’s restricted logging system. Retain enough for diagnosis, restrict access/retention, and never log enquiry bodies, credentials, session values, or environment dumps. Existing rate-limit logs use a truncated hash rather than raw IP.
- Custom 404/500 pages exist. Add an error-monitoring service only after privacy, retention, region, access, and pricing review; configure PII scrubbing and test error reporting in staging.
- No dedicated health endpoint exists. Use process/port health at first. If DB-aware readiness is required, approve a minimal endpoint and its information-disclosure policy separately; do not use the admin or enquiry endpoint as a health check.

## Database backup and recovery

- Establish retention, encryption, access control, off-host storage, recovery-point objective (RPO), recovery-time objective (RTO), and named restore owner before launch.
- For SQLite, use Python `sqlite3` Online Backup API (`source_connection.backup(destination_connection)`) to a new unique destination, then open the destination read-only and run `PRAGMA integrity_check`. Do not copy a live `.sqlite3` file directly while WAL mode is active. Back up the database and any future media separately.
- Keep each backup immutable/unique; verify size, timestamp, integrity and a cryptographic checksum. Replicate off the application host and periodically restore to a disposable environment.
- Restore procedure: put the site in maintenance/read-only mode, stop all writers, preserve the current database as a separate recovery artifact, restore the verified snapshot to the configured database path, run read-only integrity/table/count checks, start the application, smoke-test admin and routes, then reopen writes. Do not overwrite the only copy.
- The verified Phase 0 backup is a one-time baseline, not a recurring production backup system.

## SEO and launch discoverability

- `robots.txt`, the XML sitemap, canonical metadata, Open Graph/Twitter previews, and TravelAgency/breadcrumb
  structured data are implemented. Production uses `https://www.letstravels.com` as its default canonical
  origin; the apex host redirects to `www`. Verify DNS, TLS, redirects, sitemap and generated metadata after
  the domain is configured. Local development continues to use its request host.
- No verified official social-media profiles are configured. Do not add profile links or structured-data
  `sameAs` URLs until the business confirms the exact accounts.
- Verify page titles/descriptions, heading hierarchy, meaningful image alt text, broken links, structured metadata only when facts are verified, and Search Console/Bing ownership once accounts/domains are approved.
- Do not index staging; use access controls and a staging-only noindex policy.

The domain, TLS certificate, DNS records, mailboxes, and SMTP delivery have not been externally verified by
this implementation. Configuring the canonical URL does not mean the website or email service is live.

## Performance and accessibility release gates

- Measure page response times and Core Web Vitals on the approved host; image URLs are remote and may dominate load time. Use real, approved optimized images, responsive sizes, dimensions, and lazy loading below the fold.
- Review query counts and database write contention under expected enquiry bursts. SQLite and local-memory cache are single-node constraints; load-test only with synthetic/staging data.
- Confirm compressed static assets, HTTPS, caching, and no secrets/PII in logs. Add CDN only after asset origins and cache invalidation are understood.
- Keyboard-test navigation, dropdown/mobile drawer, cards and forms; test focus visibility, color contrast, form error associations, semantic headings, touch targets, and reduced-motion mode. Browser-based accessibility tooling and cross-browser checks remain launch tasks.

## Final go-live checklist

- [ ] Hosting platform, region, cost budget, persistence and ownership approved.
- [ ] Application server and fully pinned dependencies approved; `runserver` not used.
- [ ] Production database design approved; SQLite persistence validated or PostgreSQL migration separately planned.
- [ ] Secret manager variables set; no `.env` copied or committed.
- [ ] `check --deploy` clean under actual production configuration.
- [ ] `letstravels.com` DNS, TLS, apex-to-`www` redirect, allowed hosts, CSRF origins and trusted proxy CIDRs verified.
- [ ] Provider-supplied MX/SPF/DKIM/DMARC records and SMTP delivery, sender authorization, recipient, and failure logging verified.
- [ ] Shared cache selected for multi-worker production; rate limit tested across workers.
- [ ] Static collection/serving, favicon, logos, CSS/JS and image loading verified.
- [ ] Database and media backup schedules, integrity checks, off-host retention and restore drill complete.
- [ ] Monitoring, log access/retention, alert routing and health checks configured.
- [ ] SEO robots/sitemap/canonical/social-preview metadata verified against the live canonical domain; staging kept out of index.
- [ ] Full isolated regression suite and staging smoke/accessibility checks passed.
- [ ] Rollback build, database recovery plan, change window, and accountable operator confirmed.
- [ ] Production launch and DNS changes separately approved.
