Work in progress. This runbook is for making the Pocket ID and OpenCloud services public via a Cloudflare tunnel. It assumes you have a working Ansible and Terraform setup, and that your domain is active in Cloudflare.

# Runbook: go public (tunnel, Pocket ID, OpenCloud)

Run in WSL from the repo root. Prerequisite: the domain shows **Active** in Cloudflare.

## 1. Terraform (tunnel + DNS)

```bash
sops secrets/terraform.enc.yaml        # once, see secrets/terraform.enc.yaml.example
tf() { sops exec-env secrets/terraform.enc.yaml "terraform -chdir=provisioning/terraform/cloudflare $*"; }
tf init
tf plan                                 # expect: 1 tunnel, 1 config, 3 CNAME records (id, cloud, status)
tf apply
```

Terraform state stays local and git-ignored (it contains the tunnel token).

## 2. Tunnel token into SOPS

Copy the tunnel token into a SOPS-encrypted file for Ansible to use. The token is only available in plaintext for the moment between the two commands below, then it is encrypted in `secrets/cloudflared.enc.yaml`.

```bash
umask 077
printf 'TUNNEL_TOKEN: %s\n' "$(terraform -chdir=provisioning/terraform/cloudflare output -raw tunnel_token)" > secrets/cloudflared.enc.yaml
sops -e -i secrets/cloudflared.enc.yaml    # encrypts in place using the age key from .sops.yaml
head -c 200 secrets/cloudflared.enc.yaml   # must show ENC[AES256_GCM,...], not the token
```

The plaintext exists only for the moment between the two commands. To change a secret later: `sops secrets/<name>.enc.yaml` (decrypts into your editor and re-encrypts on save).

## 3. Enable cloudflared and move Pocket ID

In `provisioning/ansible/inventory/group_vars/all/main.yml` set `cloudflared` to `enabled: true`. App URLs such as `https://id.<domain>` are derived from `domain` in `zz-local.yml`.

```bash
export ANSIBLE_CONFIG=$PWD/provisioning/ansible/ansible.cfg
cd provisioning/ansible
ansible-playbook playbook/deploy.yml --check --diff
ansible-playbook playbook/deploy.yml
```

Check `https://id.<domain>` from mobile data (outside the LAN). Re-register your passkey there.

## 4. OpenCloud

1. In Pocket ID create groups `admin` and `user` and the clients in `services/opencloud/README.md`; put the generated web client ID in `zz-local.yml` (`opencloud_web_client_id`).
2. Fill `secrets/opencloud.enc.yaml`, set opencloud `enabled: true`, deploy.
3. Test: web login, desktop client, phone app, 1 GB upload through the tunnel.

## Rollback

Set the stack `enabled: false` and run `ansible-playbook playbook/down.yml -e stack_name=<stack>`; `terraform destroy` removes the tunnel and DNS records.
