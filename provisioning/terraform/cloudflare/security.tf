# Zone hardening. Token needs Zone Settings: Edit and Zone WAF: Edit in addition to DNS and Tunnel.
locals {
  zone_settings = {
    always_use_https         = "on"
    automatic_https_rewrites = "on"
    min_tls_version          = "1.2"
    tls_1_3                  = "on"
    browser_check            = "on"
    # HSTS: browsers refuse plain HTTP for a year. Subdomains excluded so a LAN name without
    # HTTPS could never be locked out; every public name is served over HTTPS by Cloudflare.
    security_header = {
      strict_transport_security = {
        enabled            = true
        max_age            = 31536000
        include_subdomains = false
        preload            = false
        nosniff            = true
      }
    }
  }
}

resource "cloudflare_zone_setting" "this" {
  for_each = local.zone_settings

  zone_id    = data.cloudflare_zone.this.zone_id
  setting_id = each.key
  value      = each.value
}

# Rate limit the identity provider: passkey and OIDC endpoints are the attractive target.
# Free plan limits: one rule, 10 s period, 10 s block.
resource "cloudflare_ruleset" "rate_limit" {
  zone_id     = data.cloudflare_zone.this.zone_id
  name        = "Rate limiting"
  description = "Limit request bursts to the identity provider"
  kind        = "zone"
  phase       = "http_ratelimit"

  rules = [{
    ref         = "id_burst"
    description = "id.<domain>: more than 60 requests in 10 s from one IP"
    expression  = "(http.host eq \"id.${local.domain}\")"
    action      = "block"
    enabled     = true
    ratelimit = {
      characteristics     = ["cf.colo.id", "ip.src"]
      period              = 10
      requests_per_period = 60
      mitigation_timeout  = 10
    }
  }]
}

# Geo-blocking: only the listed countries reach the public hostnames (tunnelled apps).
# LAN names are DNS-only and never pass through Cloudflare, so they are not affected.
resource "cloudflare_ruleset" "firewall" {
  zone_id     = data.cloudflare_zone.this.zone_id
  name        = "Custom firewall rules"
  description = "Country allowlist for the public hostnames"
  kind        = "zone"
  phase       = "http_request_firewall_custom"

  rules = [{
    ref         = "geo_allowlist"
    description = "Block requests from outside the allowed countries"
    expression  = "not (ip.src.country in {${join(" ", formatlist("\"%s\"", var.allowed_countries))}})"
    action      = "block"
    enabled     = true
  }]
}
