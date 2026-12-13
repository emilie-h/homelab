terraform {
  required_version = ">= 1.6"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 5.30"
    }
  }
}

# Authentication: export CLOUDFLARE_API_TOKEN (never put it in a file in this repo).
# Token permissions: Account > Cloudflare Tunnel: Edit; Zone > DNS: Edit; Zone > Zone: Read.
provider "cloudflare" {}
