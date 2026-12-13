variable "account_id" {
  description = "Cloudflare account ID (dashboard > any domain > Overview, right column)."
  type        = string
}

variable "domain" {
  description = "Override the domain. Empty = read it from provisioning/ansible/inventory/group_vars/all/main.yml (single source)."
  type        = string
  default     = ""
}

variable "tunnel_name" {
  type    = string
  default = "homelab"
}

variable "status_path_regex" {
  description = "Paths of Uptime Kuma exposed publicly (status page only, not the admin UI). Verify against your Kuma version."
  type        = string
  default     = "^/($|status/|assets/|api/status-page/|upload/|icon\\.svg$|favicon\\.ico$|manifest\\.json$|apple-touch-icon\\.png$)"
}

variable "allowed_countries" {
  description = "ISO country codes allowed to reach the public hostnames; everything else is blocked. Add a code temporarily when travelling."
  type        = list(string)
  default     = ["CH"]
}
