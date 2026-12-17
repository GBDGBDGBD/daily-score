# Blender and MCP setup

Use an existing working Blender connection when available. The inspection scripts also work with saved scenes and ordinary Blender Python; MCP is optional for those commands. Skill installation and Git updates are in the [README](../README.md#install).

## Blender

Install Blender from its [official download page](https://www.blender.org/download/). The validation run used Blender 5.2.1 LTS on Apple Silicon. The chosen Lab MCP extension requires Blender 5.1 or newer; check its current manifest before upgrading either component.

On macOS, Homebrew's cask downloads the official distribution and supplies a simple update route:

```sh
brew install --cask blender
brew upgrade --cask blender
```

On other systems, use Blender's official distribution or your existing package manager. Set `BLENDER` to the executable if it is not on PATH. For example, the standard macOS app contains `/Applications/Blender.app/Contents/MacOS/Blender`.

## Optional Blender Foundation Lab MCP

Follow the [official Lab guide](https://www.blender.org/lab/mcp-server/) for the current release. It has two pieces: an extension inside Blender and a separate stdio MCP server launched by Codex. They communicate over a local TCP socket.

The tested revision was version 1.0.0, commit `4309a39646e644261624bfcd2bca669b343b7621` of the [Lab repository](https://projects.blender.org/lab/blender_mcp). Its server was installed in an isolated environment:

```sh
uv tool install --python 3.12 --with 'mcp[cli]<2' \
  'git+https://projects.blender.org/lab/blender_mcp.git@4309a39646e644261624bfcd2bca669b343b7621#subdirectory=mcp'
```

Install the matching extension ZIP through Blender Preferences > Extensions > Install from Disk. If building it from source, archive the contents of `addon/blender_mcp_addon/` from that same revision with `blender_manifest.toml` at the ZIP root. Enable the extension, use `127.0.0.1:9876`, and start its server. Optional auto-start is available. The tested extension requires Blender's Online Access preference even for localhost.

Configure Codex with the actual executable paths on your system:

```sh
codex mcp add blender \
  --env BLENDER_MCP_HOST=127.0.0.1 --env BLENDER_MCP_PORT=9876 \
  --env BLENDER_PATH=/absolute/path/to/blender \
  -- /absolute/path/to/blender-mcp
```

The Lab distribution and the community implementation share the name `blender-mcp`; verify which one an existing executable belongs to before installing over it. This skill does not require switching an existing working connection.

Open Blender, confirm the extension's server is running, and start a new Codex session if the tools are not yet visible. Ask for a read-only scene summary to prove the connection. Discover current tool schemas; Lab's `execute_blender_code` accepts a `code` string and returns a JSON-serializable variable named `result`.

MCP execution has Blender's Python access. Keep the socket on localhost and review code before running it. If a connection fails, check the selected implementation, extension state, executable paths and matching host/port before changing other settings.

## Updating dependencies

Update Blender using its original installation method. For a major upgrade, check the MCP extension's compatibility first.

Update the MCP server and extension together using the upstream guide. The tested server command pins a Git commit, so it deliberately does not track new commits automatically. Select a compatible revision and reinstall it with `uv tool install --force`, then install the matching extension. Snapshot the settings being changed and repeat the live scene-summary check.

The comparator declares its dependencies inline. `uv run --python 3.12 scripts/compare.py --help` downloads them on first use and reuses the cache afterward. The probe runs in Blender's bundled Python and needs no extra packages. See [validation](../docs/validation.md) for the focused test commands after changing either script.

Primary references: [Lab source](https://projects.blender.org/lab/blender_mcp), [Homebrew Blender cask](https://formulae.brew.sh/cask/blender), [uv scripts](https://docs.astral.sh/uv/guides/scripts/), [uv tools](https://docs.astral.sh/uv/concepts/tools/).
