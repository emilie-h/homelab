# LAN-only names: home.<domain> and *.home.<domain> resolve to the server's private address.
# Not proxied: Cloudflare only answers DNS; the traffic never leaves the home network, and from
# outside the address leads nowhere. Caddy serves these names with a wildcard certificate.
resource "cloudflare_dns_record" "lan" {
  for_each = toset(["home", "*.home"])

  zone_id = data.cloudflare_zone.this.zone_id
  name    = "${each.key}.${local.domain}"
  type    = "A"
  content = local.lan_host
  proxied = false
  ttl     = 3600
  comment = "LAN only (Caddy on the home server), managed by Terraform"
}
