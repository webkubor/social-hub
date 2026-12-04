# Social Hub

Social Hub is a local social-operations dashboard and CLI service. Other
systems integrate through its CLI instead of reading its files directly.

The repository contains code and examples only. Account profiles, metrics,
drafts, media, databases, credentials, and operating decisions stay in a
local data directory and are never committed.

## Data Boundary

Set one directory for all private data:

```bash
export SOCIAL_HUB_DATA_DIR="$HOME/.local/share/social-hub"
python3 hub/hub.py doctor
```

The default is `~/.local/share/social-hub`. The CLI never falls back to the
repository directory.

## CLI Service

```bash
python3 hub/hub.py doctor
python3 hub/hub.py list
python3 hub/hub.py snapshot --json
python3 hub/hub.py review --json
python3 hub/hub.py note --kind idea --text "Example note"
python3 hub/hub.py draft content/example/drafts/post.md --json
python3 scripts/serve_ui.py
```

`snapshot`, `review`, `draft`, `juejin`, and write operations expose the
stable integration contract used by a host application. Provider commands for
publishing or platform-specific actions are configured in the private
`config.json`; the public repository contains no account-specific commands.

## Local Web UI

The server binds to `127.0.0.1` only. It serves the bundled UI and reads the
configured local data directory. Set `SOCIAL_HUB_PORT` to change the port.

## Privacy Gate

Run the same checks used by CI before every push:

```bash
python3 scripts/check_public_safety.py
python3 -m unittest discover -s tests
```

The gate rejects private data paths, binary assets, credentials, email
addresses, phone numbers, and absolute home-directory paths.
