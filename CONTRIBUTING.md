# Contributing to motion_synth

Thank you for considering a contribution! This document covers how to
make changes to this repository (pull requests and issues). For setup and
usage, see the [README](README.md).

## Issues

- Bug reports and feature requests: the issue templates will guide you.
- Security issues: do **not** open a public issue — see
  [SECURITY.md](SECURITY.md).
- Never paste an API key into an issue or a pull request.

## Contributor License Agreement (CLA)

Your first pull request triggers a bot comment. Reply with:

> I have read the CLA Document and I hereby sign the CLA

— that's it. The signature covers all your future contributions and is
shared across the nonoha repositories.

Why a CLA? Parts of nonoha are dual-licensed to fund development. You
keep your copyright; you grant VIE a license that includes relicensing.
See [CLA.md](CLA.md) for the full text.

*Corporate contributors: if your employer requires a corporate
agreement, contact VIE before submitting.*

## What lives where

This repository holds the workspace: its flows and app, `plugins/user-nodes`
and `tools/`. The engine and the other plugins are submodules; send changes
to them to their own repositories:

- [nonoha-engine](https://github.com/viestyle-dev/nonoha-engine)
- [cv-nodes](https://github.com/viestyle-dev/cv-nodes),
  [audio-nodes](https://github.com/viestyle-dev/audio-nodes),
  [genai-nodes](https://github.com/viestyle-dev/genai-nodes)

## Pull request flow

1. Fork the repository, clone it with `--recurse-submodules` into a folder
   named `motion_synth`, and create a branch.
2. Make your change and add tests.
3. Ensure the tests pass:

   ```bash
   uv sync
   uv run --with pytest pytest plugins/user-nodes/tests
   cd tools/portability && uv run pytest -q
   ```

4. Open a pull request (the template will guide you).

## Guidelines for changes

- Comments and docstrings are written in English.
- Edit graphs in the editor while the engine runs. Edit `graph.json` and
  `settings.json` by hand only while the engine is stopped: a running
  engine saves its own state over them.
- Graphs keep an editor layout: a new node needs its position in
  `settings.json` (the editor writes it; `tools/layout/` generates it).
- `nagare_core` must stay portable: no devices, files or engine-only nodes,
  so it runs in embedded hosts (`tools/portability` tests this).
- A plugin's views live in `static/views/` inside its Python package
  (`plugins/user-nodes/user_nodes/static/views/`). After changing a view
  module, regenerate its manifest with nonoha-editor's tool (after
  `npm install` in nonoha-editor), e.g.
  `node <nonoha-editor>/packages/nonoha-views/bin/view-manifest.mjs --write plugins/user-nodes/user_nodes/static/views`.
  Without `--write` it compares the manifest with the modules.
- In nodes, dispatched values are valid only during the dispatch: reuse
  output buffers, and copy what a node keeps.
- Never commit footage, `.env` or API keys.
