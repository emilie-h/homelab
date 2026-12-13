# Runbook: single sign-on with Pocket ID

Pocket ID (`https://id.<domain>`) is the OIDC provider for every app that supports it. Client secrets are entered in each app's own settings and never stored in this repo.

| App | Login via Pocket ID | Where it is configured |
|---|---|---|
| OpenCloud | yes | compose + `proxy.yaml`, see `services/opencloud/README.md` |
| Immich | yes | Immich admin UI |
| Dockhand | yes (free edition, no roles: every user is admin) | Dockhand UI |
| Paperless-ngx | possible (django-allauth) | env vars, see `services/paperless-ngx/README.md` |
| Uptime Kuma | no OIDC support | stays LAN-only with its own login |

## Common steps

1. In Pocket ID, **Admin > User groups**: create `admin` and `user` if they do not exist.
2. **Admin > OIDC clients > Add**: one client per app, with the callback URLs below. Restrict it to the groups allowed to use the app.
3. Copy the client ID and secret straight into the app's settings. Do not paste them anywhere else.
4. Test the login in a private browser window **before** disabling any local login, and keep one local admin account as a fallback.

## Immich

- Pocket ID client: name `Immich`, confidential (not public), callback URLs:
  - `http://<lan_host>:2283/auth/login`
  - `http://<lan_host>:2283/user-settings`
  - `app.immich:///oauth-callback` (mobile app)
- Immich: **Administration > Settings > Authentication Settings > OAuth**
  - Issuer URL: `https://id.<domain>/.well-known/openid-configuration`
  - Client ID / secret: from Pocket ID
  - Scope: `openid email profile`
  - Auto register: on (accounts are matched by email)
  - Mobile redirect URI override: off
- Existing users keep their data if their Immich email matches their Pocket ID email.

## Dockhand

- Pocket ID client: name `Dockhand`, confidential, PKCE on, callback URL `http://<lan_host>:3000/api/auth/oidc/callback`. Allow only the `admin` group: Dockhand controls the Docker socket.
- Dockhand: **Settings > Authentication > OIDC Providers > Add**
  - Issuer: `https://id.<domain>`
  - Client ID / secret: from Pocket ID
  - Scopes: `openid profile email`
- Keep local login enabled until OIDC works.

## Notes

- LAN apps call `https://id.<domain>` through the public DNS and the tunnel, so the server needs internet access for logins to work.
- Removing someone from a Pocket ID group blocks new logins; existing app sessions last until they expire.
