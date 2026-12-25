# BC Extensibility Advisor

The `bc-ext-advisor` skill helps prepare Business Central extensibility requests
for `microsoft/BCApps`. It classifies the request, gathers required information,
checks relevant guidance, and presents a draft. It submits an issue only after
the user explicitly approves the exact title and body.

This is advisory sample tooling, not an approval of a request or a replacement
for review by the Business Central maintainers. It does not edit, build, or run
AL source.

## Start with a draft

Install the plugin in the AI client you already use and ask for a draft.
VS Code Copilot users do not need Copilot CLI; Claude Code users do not need
Copilot. GitHub CLI and PowerShell are optional tools for automated submission,
not prerequisites for using the advisor.

Marketplace installation includes the complete skill. Do not copy files into
your repository, maintain a second skill folder, or use `--plugin-dir` for normal
installed use. After installation, start a new session and confirm discovery in
that client. Discovery in one client does not verify another client.

## Install with GitHub Copilot

Once published to the default branch, use a current GitHub Copilot CLI with
Agent Plugins 1.0 support:

```powershell
copilot plugin marketplace add microsoft/bctech
copilot plugin install bc-ext-advisor@bctech
```

Start a new session, check `/skills`, and ask:

```text
Use bc-ext-advisor to help me prepare an extensibility request.
```

You can stop after reviewing the draft and submit it manually. Drafting does not
require GitHub CLI or PowerShell. Provide the relevant Microsoft base-application
AL source or a precise object, procedure, and code excerpt. The plugin does not
include Business Central source.

For VS Code, use a version supporting Agent Plugins 1.0 and add this repository
as a plugin marketplace using the client's plugin UI. Install `bc-ext-advisor`
and verify it appears in the available skills.

## Install with Claude Code

Once published to the default branch:

```powershell
claude plugin marketplace add microsoft/bctech
claude plugin install bc-ext-advisor@bctech
```

Start a new Claude Code session and invoke:

```text
/bc-ext-advisor:bc-ext-advisor
```

The same `skills/bc-ext-advisor/` directory serves both clients. Claude Code uses
the `.claude-plugin/` manifests; Copilot uses the Agent Plugins manifests.
No separate copy of the skill or its knowledge is needed.

## Submission prerequisites

- PowerShell 7 (`pwsh`), available on Windows, Linux, and macOS.
- GitHub CLI (`gh`), authenticated to GitHub.com with `gh auth login --hostname github.com`.
- Permission to create issues and assign the `Task` issue type in the target
  repository.
- Explicit approval of the complete draft before the advisor invokes submission.

The helper defaults to `microsoft/BCApps` and explicitly uses GitHub.com even
when the active workspace uses another GitHub host. Installing the plugin does
not install these tools, authenticate the user, or grant repository permissions.
Windows and Linux packaging and mocked submission are checked in CI; interactive
client behavior and live issue permissions still require manual verification.

The helper creates the issue and then assigns its type in a separate API call.
If type assignment fails, an issue may already exist. Check the target
repository before retrying to avoid duplicate issues.

### GitHub CLI installed but not on PATH

The helper checks PATH first, then standard Windows locations under Program Files
and LocalAppData. This supports a normal Windows GitHub CLI installation without
requiring a PATH edit or restarting VS Code just for submission.

For another installation location, tell the advisor the absolute path to your
`gh` executable. It can pass that path as the helper's optional `-GhPath`.
For example, after reviewing and approving the actual draft:

```powershell
& '<installed-skill-directory>/scripts/Submit-ExtensibilityRequestDraft.ps1' `
    -Title '<approved title>' -Body '<approved body>' `
    -GhPath '<absolute-path-to-gh-executable>'
```

Replace all placeholders; these are not commands to run as written. The helper
checks GitHub.com authentication before any issue API calls. If authentication
is missing, it reports a login command using the resolved executable. It does
not install tools, change PATH, or log in for you.

### If automated submission is unavailable

Continue drafting without installing anything. Copy the final title and body,
open [a new BCApps issue](https://github.com/microsoft/BCApps/issues/new/choose),
select the extensibility request template, and paste the reviewed content.
Review it again before submitting publicly. The advisor must not claim this
manual action has been completed.

Missing PowerShell, missing `gh`, invalid executable paths, authentication errors,
and repository access/type errors should lead to specific guidance, not repeated
generic login instructions. If creation fails with an uncertain response, check
the repository before retrying. If type assignment fails after creation, the
helper reports the existing issue URL so it can be repaired without a duplicate.

## Privacy and approval

Issues in `microsoft/BCApps` are public. Do not include credentials, customer
identifiers, confidential source, or other sensitive information. Review the
complete title and body before approving submission. Declining approval must
leave GitHub unchanged.

For plugin feedback, use this repository's issues. Report vulnerabilities through
the repository's [security policy](https://github.com/microsoft/bctech/security/policy),
not a public issue.

## Package contents

```text
bc-ext-advisor/
|-- plugin.json
|-- .claude-plugin/
|   `-- plugin.json
|-- LICENSE
|-- README.md
|-- CHANGELOG.md
`-- skills/
    `-- bc-ext-advisor/
        |-- SKILL.md
        |-- knowledge/
        |-- templates/
        `-- scripts/
            `-- Submit-ExtensibilityRequestDraft.ps1
```

Keep the skill folder intact. Its knowledge, templates, and helper scripts are
resolved relative to the installed `SKILL.md`, not the user's repository.
No MCP server, Node.js package, or AL build is needed.

## Validate locally

From the repository root:

```powershell
python -m unittest discover -s plugins/tests -v
claude plugin validate .
claude plugin validate ./plugins/bc-ext-advisor
copilot --plugin-dir ./plugins/bc-ext-advisor
claude --plugin-dir ./plugins/bc-ext-advisor
```

In the new session, check `/skills` and prepare a draft from an unrelated working
directory. Exercise event, external-access, enum, and general enhancement
requests, including blocked requests, missing source, cancellation, and declined
approval. Confirm that no AL files change and no issue is created without
approval. Test actual submission only against an explicitly selected test
repository supporting the `Task` issue type; never create dummy requests in
`microsoft/BCApps`.

Run the two client commands separately and exit each when finished. In Claude
Code, invoke `/bc-ext-advisor:bc-ext-advisor`. Loading with `--plugin-dir` lets
you test these unpublished local files without installing from GitHub.
Manifest validation and mocked submission do not prove interactive behavior;
perform the draft-only checks in each client.

The client must load the plugin copy, not a same-name repository or personal skill.
Check the source shown in the skills UI when diagnosing stale behavior.

See [marketplace maintenance and updates](../README.md) for publication and
consumer update instructions.
