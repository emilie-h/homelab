# Security policy

This repository describes a personal homelab. There are no releases; only `main` is maintained.

## What is checked automatically

- Secrets: GitHub secret scanning with push protection, gitleaks over the full history
- Code and workflows: CodeQL, zizmor, ansible-lint
- Configuration and images: Trivy
- Dependencies: Dependabot alerts, Renovate updates, actions pinned to commit SHAs

Encrypted files under `secrets/` are intentional (SOPS + age); only the key holder can read them.
