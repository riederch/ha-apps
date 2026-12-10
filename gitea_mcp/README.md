# Gitea MCP

Connect MCP clients to an existing Gitea instance through Streamable HTTP at `/mcp`. The local bridge provides structured file responses, bounded file sections and binary uploads in addition to the upstream Gitea MCP tools.

The client supplies its Gitea bearer token for each request. Enable read-only mode when write tools are not needed. Binary downloads from client-provided URLs require an explicit host allowlist; publish the service only through a suitably protected HTTPS endpoint.

[Installation, configuration and security notes](https://github.com/riederch/ha-apps/blob/main/gitea_mcp/DOCS.md) · [Migration and rollback](https://github.com/riederch/ha-apps/blob/main/MIGRATIONS.md)
