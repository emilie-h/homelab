# homelab

[![ci](https://github.com/emilie-h/homelab/actions/workflows/ci.yml/badge.svg)](https://github.com/emilie-h/homelab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Infrastructure as code for a single Debian home server: Docker Compose stacks deployed with Ansible, a Cloudflare Tunnel managed with Terraform, and secrets encrypted with SOPS + age. Family-facing apps are published through the tunnel behind passkey sign-in (Pocket ID, OIDC); everything else stays on the LAN.

```text
Internet --> Cloudflare (DNS, TLS) --> cloudflared --> pocket-id / opencloud / uptime-kuma (status page)
LAN only:  immich, paperless-ngx, ollama <-- feed-enhancer (rewrites RSS items, posts to Discord by webhook)
```

## Highlights

- **Infrastructure as code:** Terraform creates the tunnel, its ingress rules and DNS records; Ansible deploys every stack from one inventory. Both read the same variables file, so the domain is defined once.
- **Secrets:** SOPS + age, decrypted on the controller and passed to Compose as environment variables, never written to the server's disk.
- **Zero-trust exposure:** no open inbound ports; public apps go through Cloudflare Tunnel and sign in with OIDC passkeys. Admin UIs stay LAN-only.
- **Hardened containers:** non-root, read-only filesystems, dropped capabilities, memory and CPU limits, healthchecks (applied where the upstream image allows it).
- **Local LLM with light MLOps:** a CPU-only model (Ollama) behind a small Python service with versioned prompt profiles, recorded lineage (model, prompt hash, latency) and an eval command to compare profiles before switching.
- **Defense in depth:** host firewall that also covers published container ports (LAN and Tailscale only), key-only SSH, automatic security updates, Cloudflare TLS/HSTS and rate limiting, read-only Docker API proxy.
- **Supply chain:** images pinned to exact versions and GitHub Actions to commit SHAs, updated through Renovate PRs.
- **CI:** yamllint, ansible-lint (production profile), `terraform fmt`/`validate`, `docker compose config`, unit tests, gitleaks secret scanning and Trivy misconfiguration/vulnerability scanning on every push.

## Stacks

| Stack | Purpose | Exposure |
|---|---|---|
| cloudflared | Tunnel to Cloudflare | outbound only |
| pocket-id | Passkey sign-in (OIDC provider) | public |
| opencloud | File sync and sharing, signs in with Pocket ID | public |
| uptime-kuma | Monitoring and status page | status page public, admin LAN |
| dockhand | Docker management UI (mounts the Docker socket) | LAN |
| backrest | Scheduled restic backups (hourly, encrypted, offsite via rclone) | LAN |
| rest-server | Append-only restic target for backups of PCs | LAN |
| caddy | Reverse proxy for LAN names `https://<name>.home.<domain>` (wildcard certificate) | LAN |
| homepage | Family start page at `https://home.<domain>` | LAN |
| immich | Photos | LAN |
| paperless-ngx | Document archive with OCR | LAN |
| scrutiny | Disk health (SMART) with failure prediction | LAN |
| ollama | CPU-only local model server | internal network only |
| [feed-enhancer](services/feed-enhancer/README.md) | Rewrites RSS titles and summaries with the local model, keeps the image, posts to Discord | LAN, outbound webhook |

## Layout

```text
infrastructure/   shared plumbing (cloudflared)
services/         one folder per app (compose.yaml, README where setup is needed)
provisioning/
  ansible/        inventory, deploy/down playbooks, "stack" role
  terraform/      Cloudflare tunnel and DNS
secrets/          *.enc.yaml encrypted with SOPS + age; *.example show the expected keys
docs/runbooks/    step-by-step procedures
```

## Requirements

- **Controller** (Linux, macOS or WSL): Ansible, Terraform, SOPS, age.
- **Server:** Debian with Docker and the Compose plugin; an SSH user in the `docker` group with key login.
- **Domain** on Cloudflare (free plan) for the public part.

## Quick start

**1. SSH key login** (standard OpenSSH, no extra config needed):

```bash
ssh-keygen -t ed25519                      # creates ~/.ssh/id_ed25519 if you have none
ssh-copy-id -i ~/.ssh/id_ed25519.pub <user>@<server-ip>
ssh <user>@<server-ip>                     # must log in without a password
```

**2. Your values:** copy `provisioning/ansible/inventory/group_vars/all/zz-local.yml.example` to `zz-local.yml` (git-ignored) and set `domain`, `server_user`, `lan_host` (and `ssh_key` if not `~/.ssh/id_ed25519`). Defaults and the stack list are in `main.yml`.

**3. Secrets:** create your own age key, put its public key in `.sops.yaml`, then per stack:

```bash
cp secrets/pocket-id.enc.yaml.example secrets/pocket-id.enc.yaml   # edit values
sops -e -i secrets/pocket-id.enc.yaml                               # later edits: sops secrets/pocket-id.enc.yaml
```

Keep the age private key (`~/.config/sops/age/keys.txt`) backed up outside the repo: without it the secrets are lost.

**4. Deploy:**

```bash
cd provisioning/ansible
export ANSIBLE_CONFIG=$PWD/ansible.cfg   # needed under /mnt/c in WSL (world-writable folders are ignored)
ansible-galaxy collection install -r requirements.yml
ansible homelab -m ping                             # checks the SSH connection
ansible-playbook playbook/deploy.yml --check --diff # dry run
ansible-playbook playbook/deploy.yml                # all enabled stacks
ansible-playbook playbook/deploy.yml -e only=pocket-id
ansible-playbook playbook/down.yml -e stack_name=pocket-id
```

**5. Tunnel and DNS** (credentials in `secrets/terraform.enc.yaml`, see its `.example`):

```bash
sops exec-env secrets/terraform.enc.yaml 'terraform -chdir=provisioning/terraform/cloudflare plan'
```

Full procedure, including the tunnel token and OIDC setup: [docs/runbooks/go-public.md](docs/runbooks/go-public.md). Single sign-on for the other apps: [docs/runbooks/sso.md](docs/runbooks/sso.md).

## LAN names

Instead of `IP:port`, LAN services answer at `https://<name>.home.<domain>` with a valid certificate:

- Terraform publishes `home.<domain>` and `*.home.<domain>` as DNS-only records pointing to the server's private address (`lan.tf`). From outside the home the address leads nowhere.
- Caddy obtains one wildcard certificate through the Cloudflare DNS challenge (token with DNS: Edit only, in `secrets/caddy.enc.yaml`), so service names never appear in public certificate logs.
- Routes are in `services/caddy/Caddyfile`; site-specific ones go in git-ignored `private/caddy/*.caddy`.

If a router blocks DNS answers with private addresses ("DNS rebinding protection"), allow the domain there or use a local DNS server.

## Security

- `playbook/host.yml` (run once with `-K`, needs sudo): nftables firewall in its own table, so it never flushes Docker's rules; it drops anything not from the LAN, Tailscale or local Docker networks, including traffic to published container ports and over IPv6. It also enforces key-only SSH (validated with `sshd -t` before reload), enables unattended security upgrades and caps journald. The firewall is applied with an automatic rollback: if a new SSH connection fails after loading, the rules are removed after two minutes.
- Cloudflare zone settings and a rate-limiting rule for the identity provider are managed in `security.tf`.
- Accepted scanner findings are listed with their reasons in `.trivyignore.yaml`.

## Notes

- `services/opencloud/config/` is adapted from [opencloud-eu/opencloud-compose](https://github.com/opencloud-eu/opencloud-compose) (Apache-2.0).
- Site-specific configuration (for example feed-enhancer's feeds and webhooks) lives in a git-ignored `private/<stack>/` folder that Ansible copies to the server with owner-only permissions.

## License

[MIT](LICENSE)
