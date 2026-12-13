output "tunnel_id" {
  value = cloudflare_zero_trust_tunnel_cloudflared.homelab.id
}

output "hostnames" {
  value = [for r in cloudflare_dns_record.public : r.name]
}

# terraform output -raw tunnel_token   (goes into secrets/cloudflared.enc.yaml, see README)
output "tunnel_token" {
  value     = data.cloudflare_zero_trust_tunnel_cloudflared_token.homelab.token
  sensitive = true
}
