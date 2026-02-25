# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This repository contains a **Dev Container configuration** for running Claude Code in a sandboxed Docker environment. There is no application source code — the repo is purely environment configuration.

## Repository Structure

- `.devcontainer/Dockerfile` — Container image based on `node:20`; installs system tools (git, zsh, fzf, gh, iptables, ipset, jq, vim, nano), git-delta, Powerline10k zsh theme, and Claude Code CLI globally via npm
- `.devcontainer/devcontainer.json` — VS Code Dev Container spec; mounts workspace at `/workspace` and Claude config at `/home/node/.claude`, runs as user `node`, sets `NODE_OPTIONS=--max-old-space-size=4096`
- `.devcontainer/init-firewall.sh` — Firewall initialization script run at container start via `postStartCommand`

## Firewall Architecture

The container runs with `NET_ADMIN` and `NET_RAW` capabilities to support iptables. On every container start, `init-firewall.sh` (run as root via passwordless sudo) configures egress filtering with a **default DROP policy**:

1. Fetches GitHub IP ranges from `api.github.com/meta` and aggregates them into an `ipset` named `allowed-domains`
2. DNS-resolves additional allowed domains and adds their IPs to the same ipset:
   - `registry.npmjs.org`, `api.anthropic.com`, `sentry.io`, `statsig.anthropic.com`, `statsig.com`, VS Code marketplace/update endpoints
3. Allows the host network (auto-detected via default route `/24`)
4. Applies `OUTPUT DROP` default policy, permitting only traffic to `allowed-domains` ipset
5. Verifies by confirming `https://example.com` is blocked and `https://api.github.com` is reachable

The firewall must be re-initialized if the container restarts (handled automatically by `postStartCommand`).

## Dev Container Build Args

Controlled via `devcontainer.json` build args:

- `CLAUDE_CODE_VERSION` (default: `latest`)
- `GIT_DELTA_VERSION` (default: `0.18.2`)
- `ZSH_IN_DOCKER_VERSION` (default: `1.2.0`)
- `TZ` (default: `America/Los_Angeles`, inherits from host `$TZ`)

- 日本語で対応
- . .venv/bin/activate　内で実行
