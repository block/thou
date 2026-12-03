# Thou for Buzz

Thou (`org.block.thou`) is an optional local Buzz desktop plugin. It adds a **Thou** home page for a separate public thou store. This is a local implementation, not a released plugin or a claim of thou protocol conformance. The packaging tests use temporary stores; they do not verify a live Buzz or model-provider installation.

## Install a built folder

Use a trusted copy of the complete built folder, including `install.py` and `runtime/`. You need Buzz desktop with API v1, host commands, relay, and managed-agent tools. Python 3.9 or newer on macOS or Linux must be available to Buzz as `python3`. You do not need Node to install a built folder.

```sh
python3 -I "/absolute/path/to/dist/install.py"
```

The installer prints the absolute `buzz` folder to import. It defaults to `~/Library/Application Support/org.block.thou` on macOS or `~/.local/share/org.block.thou` on Linux. To choose another location, pass `--app-dir "/absolute/path/to/new-app-directory"`. Use a user-owned location outside any personal store, with no symlink components, on a filesystem that supports Unix permissions and atomic no-replace renames. An identical install reuses the same version; a different build gets a separate version. Keep the installed version in place: its manifest points to its own runtime by absolute path.

In Buzz desktop, open **Settings → Plugins → Manage plugins**, import the printed folder, and review the six local commands before installing. The installer does not contact a plugin registry, install into Buzz, or enable anything. Do not import `dist` or the source checkout directly. This public distribution uses local folder import only; there is no plugin marketplace listing here.

## Use and limits

- Open **Thou** and it mounts your store by itself following S1.1: `$ME_HOME` if set and non-empty, otherwise `~/.me`, and shows the resolved path (H1.8). Nothing is created or sent automatically. To use a separate store folder, start Buzz with `ME_HOME` set. Following S2.2, unknown top-level entries are ignored without reading them and reported in a notice; hidden entries starting with `.` are ignored silently.
- The local context view reads person and watch entries and pending proposals. In the UI you can start a store, change its memory policy, or accept or refuse a displayed proposal. These writes require explicit approval. The six native commands are fixed: `status`, `context`, `pending`, `decide`, `start`, `policy`. Buzz caps each command at 64 KiB of input, 1 MiB of output, and 5 seconds.
- The only briefing evidence source is mentions of the connected Buzz account: the last 7 days, at most 40 items, retaining up to 240 characters of each first-line header. No threads, broader Buzz conversations, email, calendar, documents, code, or Slack are queried. Select a managed agent you own, inspect the preview, and approve **Send** to request a briefing. There is no background send.
- The selected agent and its configured model provider can receive the previewed personal entries, mention headers, and your instruction. Buzz messages, tool results, and provider copies may be retained after the view clears. Cancel, memory off, disable, and removal do not retract delivered data or stop an agent session already started. Generated confidence is not independent evidence.
- Memory off stops local recall and memory writes other than changing the switch. It does not erase the store, apply to other software, or prevent a manually requested briefing from using only mention headers. The added agent tools are scoped to the approved agent, DM, connection, and request lifetime. That scope is not an OS sandbox. Buzz plugins and native commands run with your access.
- Disabling or removing Thou in Buzz clears its in-memory state and unregisters its tools. It leaves the store, provider copies, and installed application folders alone. To remove the app files, remove the plugin in Buzz first, then remove only the app directory; its version folders are read-only by design.

## Build from source

With Node 24 or newer and Python 3.9 or newer:

```sh
cd layer/buzz
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run build
```

The build writes `layer/buzz/dist/`. Share the complete folder, not just `plugin.js`. For another output, pass `npm run build -- --out-dir /absolute/path/to/new-bundle`; the build does not replace existing directories. The build uses the pinned Rolldown bundler from the Buzz toolchain. It embeds the local JavaScript and inline styles in one API v1 ESM module and ships only the public Python bridge and its layer dependencies. Buzz supplies React at runtime.
