# Cloudflared Origin Auth

Connect Home Assistant and additional internal services through Cloudflare Tunnel. For locally managed tunnels, individual additional HTTP(S) hosts can require Basic or Bearer authentication at a loopback-only reverse proxy.

Client credentials are removed before forwarding to the origin. Remote-managed tunnels use Cloudflare-side policy; local authentication fields cannot be combined with remote tunnel tokens. Client authentication does not certify origin TLS trust; see the security notes and migration status in the documentation.

[Installation, configuration and security notes](https://github.com/riederch/ha-apps/blob/main/cloudflared_auth/DOCS.md) · [Migration and rollback](https://github.com/riederch/ha-apps/blob/main/MIGRATIONS.md)
