# Gitea Runner

Run trusted, lightweight Gitea Actions workflows inside the Home Assistant app container. Git, Python and Node.js 24 are included. Runner 6 requires a reviewed, pinned Node-based checkout action; the legacy built-in checkout is no longer available.

Experimental host-mode app. Registration is persistent, and inherited Home Assistant API tokens are removed before starting the runner. No Docker socket, supervisor API or privileged host access is supplied. Assign only trusted repositories and workflows.

[Installation, configuration and security notes](https://github.com/riederch/ha-apps/blob/main/gitea_runner/DOCS.md) · [Migration and rollback](https://github.com/riederch/ha-apps/blob/main/MIGRATIONS.md)
