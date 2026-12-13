# Paperless-ngx

Scans, OCR and archive for documents. **LAN only** (port 8010): the content is sensitive, so it stays off the tunnel.

## Secrets

```bash
cp secrets/paperless-ngx.enc.yaml.example secrets/paperless-ngx.enc.yaml
# edit the values, then:
sops -e -i secrets/paperless-ngx.enc.yaml
```

## Backups

With any file backup tool (e.g. restic or Backrest), back up `<data_dir>/paperless/{data,media}` and a `document_exporter` dump:

```bash
docker exec paperless-webserver-1 document_exporter ../export
```

Do not back up `postgres/` as files while running; the exporter output is the reliable copy.

## Later: sign in with Pocket ID

Paperless supports OIDC through django-allauth (`PAPERLESS_APPS=allauth.socialaccount.providers.openid_connect` and `PAPERLESS_SOCIALACCOUNT_PROVIDERS`). Create a Pocket ID client with callback `http://<lan-host>:8010/accounts/oidc/pocketid/login/callback/`. Verify against the Paperless docs before enabling.

## Input

Drop files into `<data_dir>/paperless/consume` or use the web upload.
