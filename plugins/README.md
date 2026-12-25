# Business Central agent plugins

This repository provides agent plugins through the bctech marketplace catalogs
for [GitHub Copilot](../.github/plugin/marketplace.json) and
[Claude Code](../.claude-plugin/marketplace.json).
Plugins package skills and their supporting files so users do not need to copy
them into each project.

| Plugin | Purpose |
|---|---|
| [bc-ext-advisor](bc-ext-advisor/README.md) | Prepare Business Central extensibility requests and submit an approved draft to microsoft/BCApps. |

## Install with GitHub Copilot CLI

```powershell
copilot plugin marketplace add microsoft/bctech
copilot plugin install bc-ext-advisor@bctech
```

Start a new session and check `/skills` for the installed skill. The marketplace
name is `bctech`, as declared in the catalog.

## Install with Claude Code

After these files are published to the repository's default branch:

```powershell
claude plugin marketplace add microsoft/bctech
claude plugin install bc-ext-advisor@bctech
```

Start a new Claude Code session and invoke
`/bc-ext-advisor:bc-ext-advisor`. Both clients use the same skill files; only
the discovery manifests differ. This packaging targets Claude Code, not
ordinary claude.ai chat.

## Update with GitHub Copilot CLI

```powershell
copilot plugin marketplace update bctech
copilot plugin update bc-ext-advisor@bctech
```

Start a new session after updating. Updating the catalog alone does not update
an installed plugin.

Copilot CLI 1.0.114 and later support session-start updates for custom
marketplaces that opt in. In your Copilot CLI user settings, add
`"autoUpdate": true` to the existing `bctech` entry under
`extraKnownMarketplaces`, preserving its generated `source`. Global `autoUpdate`
must also be enabled. Repository settings cannot opt users into marketplace
auto-updates. Updates do not replace content in an already-running session.

For other clients, follow their plugin installation and update documentation;
do not assume that CLI settings apply to VS Code.

## Update with Claude Code

```powershell
claude plugin marketplace update bctech
claude plugin update bc-ext-advisor@bctech
```

Start a new session after updating. Configure automatic updates through Claude
Code's own marketplace settings; Copilot settings do not control Claude Code.

## Maintain the marketplace

Each plugin lives under `plugins/<plugin-name>/` and has a root `plugin.json`
for Copilot and a `.claude-plugin/plugin.json` for Claude Code.
Skills must be immediate subdirectories of that plugin's `skills/` folder, each
containing `SKILL.md`. Keep all runtime dependencies inside the plugin folder;
do not use symlinks or refer to a maintainer's checkout.

Add matching catalog entries in both clients' catalogs with a repository-relative
`source` pointing to the same plugin folder. Keep the two plugin manifests'
metadata and versions identical except for Copilot's schema declaration.
The tests detect catalog and manifest drift. Keep marketplace, plugin, and skill
names stable; never duplicate the skill files for different clients.

Maintain released content here as the source of truth. Edits in another
repository are not synchronized automatically. To release an update:

1. Change the plugin files, update its version and changelog, and run validation.
2. Open a pull request and have the changes reviewed.
3. Merge into the default branch. Users receive the changes through a plugin
   update; changes on an unpublished feature branch are not available to them.

From the repository root, run:

```powershell
python -m unittest discover -s plugins/tests -v
claude plugin validate .
claude plugin validate ./plugins/bc-ext-advisor
```

The tests require Python 3.11 or later and PowerShell 7 (`pwsh`). The
`Validate agent plugins` workflow runs them on Windows and Linux. They validate
packaging and mock GitHub calls; they do not create issues or evaluate the
advisor's conversational quality.

See GitHub's [plugin authoring documentation](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-creating)
and [marketplace publishing documentation](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/create-and-share-plugin-marketplaces),
and Claude Code's [marketplace documentation](https://code.claude.com/docs/en/plugins/create-marketplace).
