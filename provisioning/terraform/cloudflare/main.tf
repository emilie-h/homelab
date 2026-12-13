locals {
  # Same files Ansible reads: defaults in main.yml, real values in the git-ignored zz-local.yml.
  vars_dir   = "${path.module}/../../ansible/inventory/group_vars/all"
  main_vars  = yamldecode(file("${local.vars_dir}/main.yml"))
  local_vars = fileexists("${local.vars_dir}/zz-local.yml") ? yamldecode(file("${local.vars_dir}/zz-local.yml")) : {}
  domain     = var.domain != "" ? var.domain : try(local.local_vars.domain, local.main_vars.domain)
  lan_host   = try(local.local_vars.lan_host, local.main_vars.lan_host)

  # hostname => origin service, reached over the Docker network "proxy" by container/service name
  public_services = {
    "id"    = "http://pocket-id:1411"
    "cloud" = "http://opencloud:9200"
  }
}

data "cloudflare_zone" "this" {
  filter = {
    name = local.domain
  }
}

resource "cloudflare_zero_trust_tunnel_cloudflared" "homelab" {
  account_id = var.account_id
  name       = var.tunnel_name
  config_src = "cloudflare" # ingress rules managed below, not in a local file
}

resource "cloudflare_zero_trust_tunnel_cloudflared_config" "homelab" {
  account_id = var.account_id
  tunnel_id  = cloudflare_zero_trust_tunnel_cloudflared.homelab.id

  config = {
    ingress = concat(
      [for name, service in local.public_services : {
        hostname = "${name}.${local.domain}"
        service  = service
      }],
      [
        # status page only: the Uptime Kuma admin UI stays private
        {
          hostname = "status.${local.domain}"
          service  = "http://uptime-kuma:3001"
          path     = var.status_path_regex
        },
        { service = "http_status:404" },
      ]
    )
  }
}

resource "cloudflare_dns_record" "public" {
  for_each = toset(concat(keys(local.public_services), ["status"]))

  zone_id = data.cloudflare_zone.this.zone_id
  name    = "${each.key}.${local.domain}"
  type    = "CNAME"
  content = "${cloudflare_zero_trust_tunnel_cloudflared.homelab.id}.cfargotunnel.com"
  proxied = true
  ttl     = 1 # automatic
}

data "cloudflare_zero_trust_tunnel_cloudflared_token" "homelab" {
  account_id = var.account_id
  tunnel_id  = cloudflare_zero_trust_tunnel_cloudflared.homelab.id
}
