# Security Policy

## Reporting a Vulnerability

Please use GitHub's **Private Vulnerability Reporting**
(Security tab → "Report a vulnerability") on this repository.
Do not open public issues for security reports.

## Scope

- **Network.** The engine serves the app (`/app`), the editor (`/editor`)
  and an HTTP/WebSocket API without authentication. Started with the
  README's command, it listens on `127.0.0.1` only. A built app listens on all network
  interfaces (`default-host = "0.0.0.0"` in `pyproject.toml`), so any
  device on the network can open the app and the editor and change the
  graph: use it on networks you trust, or set `default-host` to
  `127.0.0.1`.
- **API keys** are environment values (the workspace's `.env`, or the OS
  environment). The graph stores only the value's name; `.env` is ignored
  by git and never published, exported or copied into a build.
- **Data sent out.** With the AI on, preview frames and motion
  measurements go to the chosen LLM provider (see
  [genai-nodes](https://github.com/viestyle-dev/genai-nodes)). The camera
  stays off until you choose it in the app.
- **Files.** The workspace reads the video files you put in
  `data/footage/`, decoded by OpenCV; use files you trust.

Vulnerabilities in the engine or in a plugin belong to that project: see
the security policy of [nonoha-engine](https://github.com/viestyle-dev/nonoha-engine),
[cv-nodes](https://github.com/viestyle-dev/cv-nodes),
[audio-nodes](https://github.com/viestyle-dev/audio-nodes) or
[genai-nodes](https://github.com/viestyle-dev/genai-nodes).

## Supported versions

Security fixes target the latest version on `main`.
