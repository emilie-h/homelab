# CLAUDE.md

Guidance for Claude Code in this repo. Public portfolio repo: keep everything generic and professional.

## What this is

Infrastructure as code for one Debian home server: Docker Compose stacks deployed by Ansible, Cloudflare Tunnel + DNS by Terraform, secrets with SOPS + age. See README.md for the stack list and layout.

## Hard rules

- **No personal values in tracked files**: real domain, usernames, LAN IPs, hostnames and site-specific config live only in git-ignored files (`provisioning/ansible/inventory/group_vars/all/zz-local.yml`, `private/`). Tracked files use placeholders (`example.com`, `youruser`, `192.168.1.10`, `<domain>`).
- **Never print, log or echo a secret** (tokens, webhook URLs, passwords, client secrets), not even to check it. Verify secrets by length, count or `grep -c`, never by displaying them. Do not `cat` or `grep` lines of `private/` or decrypted SOPS files.
- Secrets go in `secrets/<stack>.enc.yaml` (SOPS-encrypted, committed) with a plain `<stack>.enc.yaml.example` listing the keys. Edit with `sops secrets/<file>`; create from stdin with `sops -e --filename-override secrets/<file> /dev/stdin`.
- Ansible passes secrets to Compose as environment variables; they are never written to the server's disk.
- Never publish an admin UI or anything mounting the Docker socket through the tunnel. Public hostnames are only those in `provisioning/terraform/cloudflare/main.tf`.
- Ask before destructive or outward-facing actions (deleting data, `terraform apply`, pushing, changing visibility).

## Commands (run in WSL from the repo root)

```bash
export ANSIBLE_CONFIG=$PWD/provisioning/ansible/ansible.cfg   # required under /mnt/c
cd provisioning/ansible
ansible homelab -m ping
ansible-playbook playbook/deploy.yml --check --diff            # dry run
ansible-playbook playbook/deploy.yml -e only=<stack>           # deploy one stack
ansible-playbook playbook/down.yml -e stack_name=<stack>
ansible-playbook playbook/host.yml -K --check --diff            # host baseline: needs the user's sudo password, the user runs it

# Terraform (credentials from SOPS, state is local and git-ignored)
sops exec-env secrets/terraform.enc.yaml 'terraform -chdir=provisioning/terraform/cloudflare plan'
```

`sops exec-env` runs `/bin/sh`, not bash: no bash-only syntax inside it.

## Checks before committing (same as CI)

```bash
yamllint .
(cd provisioning/ansible && ansible-lint playbook/ roles/)       # production profile must pass
terraform -chdir=provisioning/terraform/cloudflare fmt -check
(cd services/feed-enhancer && python -m unittest discover -s tests -t .)
```

Then grep tracked files for personal values (domain, username, LAN IP) and expect no match.

## Conventions

- Images are pinned to exact tags (no `latest`); GitHub Actions to full commit SHAs. Renovate proposes updates.
- One folder per stack under `services/` (or `infrastructure/`) with `compose.yaml`; register it in `group_vars/all/main.yml` under `stacks` (`name`, `path`, `enabled`, optional `project`, `env`, `dirs`).
- Paths come from variables (`DATA_DIR`, `home_dir`), never hard-coded. Defaults with `${VAR:-default}`, required values with `${VAR:?message}`.
- `project:` adopts an existing Compose project name so running containers are updated in place; keep it for stacks that predate the repo.
- `dirs:` are created only when missing; never chmod/chown existing data dirs (databases own theirs).
- Hardening by default where the image allows: non-root `user`, `read_only`, `cap_drop: [ALL]`, `no-new-privileges`, memory/CPU limits, healthcheck, log rotation.
- LAN-only services publish a port; tunnelled services join the external `proxy` network; LLM clients join `llm`.
- Markdown: blank lines around headings, lists and code fences; fenced blocks have a language.
- The server user has no passwordless sudo: privileged host changes are done by the user. Deploys need no `become`.
- Commits: small, imperative subject, body says why.

