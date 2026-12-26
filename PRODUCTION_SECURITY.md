# Production security and deployment notes

This project remains a Django application with SQLite as its local database. No hosting provider is assumed here.

## Required production environment configuration

Set `DJANGO_ENV=production`, `DJANGO_DEBUG=False`, a long random `DJANGO_SECRET_KEY`, explicit comma-separated `DJANGO_ALLOWED_HOSTS`, and HTTPS-only `DJANGO_CSRF_TRUSTED_ORIGINS` matching those hosts. Configure `EMAIL_HOST` and `ENQUIRY_NOTIFICATION_EMAIL`; SMTP sender and authentication settings can be supplied through `DEFAULT_FROM_EMAIL`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_PORT`, `EMAIL_USE_TLS`, and `EMAIL_USE_SSL`. Never put real values in source control or support reports.

HTTPS redirect and secure session/CSRF cookies are enabled in production. HSTS defaults to one year with subdomains and preload enabled; only use those settings after every affected hostname is HTTPS-ready. `DJANGO_SECURE_SSL_REDIRECT` and `DJANGO_SECURE_HSTS_SECONDS` are the supported controls.

## Reverse proxies

The app does not trust forwarded client-IP headers by default. If a controlled reverse proxy terminates TLS, set `DJANGO_TRUST_PROXY_SSL_HEADER=True` and configure `DJANGO_TRUSTED_PROXY_CIDRS` with the exact proxy peer networks. The proxy must overwrite forwarded protocol and client-IP headers. Never set broad public networks as trusted proxies. If proxy trust is not configured, serve HTTPS directly or configure the actual proxy before enabling the SSL header setting.

## Cache and rate limiting

Development uses Django's local-memory cache. It keeps the current rate limit operational for a single process. Production with multiple workers or instances needs a shared cache backend so all workers apply the same limits. Select and configure that backend as part of the hosting decision; this project does not add a cache dependency or provider-specific configuration.

## Static files and media

Run `collectstatic` during deployment and serve `STATIC_ROOT` through the selected production web server or static-file service. Django serves media URLs only in debug mode. There are currently no file/image upload model fields, so production uploads are not implemented. If uploads are added later, choose private/public storage, validation, backup, and delivery behavior before enabling them.

## Content Security Policy and external resources

Inline JavaScript is not permitted by the CSP. Existing templates use an external same-origin JavaScript file. Inline styles remain permitted because templates contain inline style attributes. Google Fonts and HTTPS images are currently allowed; remote image URLs should be reviewed and controlled because CSP permits HTTPS image sources broadly for existing catalog support. Tightening style CSP further requires moving inline style attributes into stylesheet rules or applying nonces/hashes.

## Request limits and logs

Request and in-memory file limits are 2 MiB. There is no application upload model. Enquiry rate-limit logs contain a hashed IP fragment and scope only; do not log submitted form bodies, SMTP credentials, or environment values. Staff notifications fail without interrupting a visitor response, while production configuration now rejects the console-only email backend.
