import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / ".github" / "plugin" / "marketplace.json"
CLAUDE_CATALOG = ROOT / ".claude-plugin" / "marketplace.json"
SCRIPT = (
    ROOT
    / "plugins"
    / "bc-ext-advisor"
    / "skills"
    / "bc-ext-advisor"
    / "scripts"
    / "Submit-ExtensibilityRequestDraft.ps1"
)


class MarketplaceTests(unittest.TestCase):
    def test_claude_and_copilot_share_catalog_entries_and_plugin_content(self):
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        claude_catalog = json.loads(CLAUDE_CATALOG.read_text(encoding="utf-8"))
        self.assertEqual(catalog, claude_catalog, "Client catalogs have drifted")
        for entry in catalog["plugins"]:
            with self.subTest(plugin=entry["name"]):
                source = (ROOT / entry["source"]).resolve()
                copilot_manifest = json.loads(
                    (source / "plugin.json").read_text(encoding="utf-8")
                )
                claude_manifest = json.loads(
                    (source / ".claude-plugin" / "plugin.json").read_text(
                        encoding="utf-8"
                    )
                )
                copilot_manifest.pop("$schema")
                self.assertEqual(
                    copilot_manifest, claude_manifest,
                    "Plugin metadata or versions have drifted between clients",
                )
                self.assertNotIn(
                    "skills", claude_manifest,
                    "Use the same default skills directory in both clients",
                )
                self.assertFalse((source / ".claude-plugin" / "skills").exists())
                self.assertTrue((source / "skills" / entry["name"] / "SKILL.md").is_file())

    def test_catalog_resolves_complete_plugin_packages(self):
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.assertRegex(catalog["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        self.assertTrue(catalog["plugins"])
        names = set()
        for entry in catalog["plugins"]:
            with self.subTest(plugin=entry["name"]):
                self.assertNotIn(entry["name"], names)
                names.add(entry["name"])
                source = (ROOT / entry["source"]).resolve()
                self.assertTrue(source.is_relative_to(ROOT))
                manifest = json.loads(
                    (source / "plugin.json").read_text(encoding="utf-8")
                )
                self.assertEqual(entry["name"], manifest["name"])
                self.assertEqual(
                    manifest["$schema"],
                    "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
                )
                self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+(?:-[\w.-]+)?$")
                self.assertTrue((source / "LICENSE").is_file())
                skills = list((source / "skills").glob("*/SKILL.md"))
                self.assertTrue(skills, "No discoverable skills in plugin")
                self.assertEqual(
                    set(skills), set((source / "skills").rglob("SKILL.md")),
                    "A nested skill would not be discovered",
                )
                for skill in skills:
                    text = skill.read_text(encoding="utf-8")
                    frontmatter = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
                    self.assertIsNotNone(frontmatter, str(skill))
                    name = re.search(
                        r"^name:\s*([a-z0-9-]+)\s*$",
                        frontmatter[1],
                        re.M,
                    )
                    self.assertIsNotNone(name, str(skill))
                    self.assertEqual(name[1], skill.parent.name)
                    self.assertRegex(frontmatter[1], r"(?m)^description:\s*\S")
                    for reference in re.findall(
                        r"`((?:knowledge|templates|scripts)/[^`\n]*)`", text
                    ):
                        target = (skill.parent / reference).resolve()
                        self.assertTrue(target.is_relative_to(source))
                        self.assertTrue(target.exists(), reference)

    def test_submission_script_has_valid_powershell_syntax(self):
        result = self.run_powershell(
            r"""
$tokens = $null
$parseErrors = $null
[System.Management.Automation.Language.Parser]::ParseFile(
    $env:ADVISOR_SCRIPT, [ref]$tokens, [ref]$parseErrors) | Out-Null
if ($parseErrors.Count) { throw ($parseErrors | Out-String) }
"""
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_submission_targets_public_host_and_preserves_approved_draft(self):
        title = '[Event request][Table 27 "Item"] expose $value'
        body = "## Why?\nA partner's scenario.\n```al\nMessage('$value');\n```"
        result = self.run_powershell(
            r"""
$ErrorActionPreference = 'Stop'
$global:AdvisorCalls = [System.Collections.Generic.List[object]]::new()
function global:gh {
    $arguments = @($args)
    $global:AdvisorCalls.Add($arguments)
    $global:LASTEXITCODE = 0
    $hostIndex = [Array]::IndexOf($arguments, '--hostname')
    if ($hostIndex -lt 0 -or $arguments[$hostIndex + 1] -ne 'github.com') {
        throw 'GitHub.com must be selected independently of the active workspace.'
    }
    switch ($global:AdvisorCalls.Count) {
        1 {
            if ($arguments[0] -ne 'auth' -or $arguments[1] -ne 'status') {
                throw 'Authentication must be checked before issue API calls.'
            }
        }
        2 {
            '{"data":{"repository":{"issueTypes":{"nodes":[{"id":"task-id","name":"Task"}]}}}}'
        }
        3 {
            if ($arguments -notcontains "title=$env:ADVISOR_TITLE") { throw 'Title changed.' }
            if ($arguments -notcontains "body=$env:ADVISOR_BODY") { throw 'Body changed.' }
            if ($arguments -notcontains '/repos/test-owner/test-repo/issues') {
                throw 'Explicit test repository was not respected.'
            }
            '{"node_id":"issue-id","number":42,"html_url":"https://github.com/test-owner/test-repo/issues/42"}'
        }
        4 {
            if ($arguments -notcontains 'issueId=issue-id') { throw 'Wrong issue.' }
            if ($arguments -notcontains 'issueTypeId=task-id') { throw 'Wrong type.' }
            '{"data":{"updateIssue":{"issue":{"number":42}}}}'
        }
        default { throw 'Unexpected GitHub call.' }
    }
}
& $env:ADVISOR_SCRIPT -Title $env:ADVISOR_TITLE -Body $env:ADVISOR_BODY -Repo 'test-owner/test-repo'
if ($global:AdvisorCalls.Count -ne 4) { throw 'Submission did not complete.' }
""",
            ADVISOR_TITLE=title,
            ADVISOR_BODY=body,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(
            "Extensibility request 42 (https://github.com/test-owner/test-repo/issues/42) is created.",
            result.stdout,
        )

    def test_authentication_failure_does_not_create_issue(self):
        result = self.run_powershell(
            r"""
$ErrorActionPreference = 'Stop'
$global:AdvisorCalls = 0
function global:gh {
    if ($args[0] -ne 'auth' -or $args[1] -ne 'status') {
        throw 'Only authentication may be attempted.'
    }
    $global:AdvisorCalls++
    if ($global:AdvisorCalls -gt 1) { throw 'Issue creation must not be attempted.' }
    $global:LASTEXITCODE = 1
}
try {
    & $env:ADVISOR_SCRIPT -Title 'Test draft' -Body 'Test body' -Repo 'test-owner/test-repo'
    throw 'Expected an authentication failure.'
} catch {
    if ($_.Exception.Message -notlike '*authentication for GitHub.com is unavailable*gh auth login --hostname github.com*No issue was created*') { throw }
}
if ($global:AdvisorCalls -ne 1) { throw 'Unexpected GitHub calls.' }
exit 0
"""
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("is created.", result.stdout)

    def test_missing_cli_and_invalid_explicit_path_do_not_attempt_submission(self):
        for mode in ("missing", "invalid-path"):
            with self.subTest(mode=mode):
                result = self.run_powershell(
                    r"""
$ErrorActionPreference = 'Stop'
function global:Get-Command { return $null }
function global:gh { throw 'No GitHub call may run.' }
$parameters = @{ Title = 'Approved draft'; Body = 'Body'; Repo = 'test-owner/test-repo' }
if ($env:ADVISOR_MODE -eq 'invalid-path') { $parameters.GhPath = 'relative-gh' }
try {
    & $env:ADVISOR_SCRIPT @parameters
    throw 'Expected prerequisite failure.'
} catch {
    $message = $_.Exception.Message
    if ($env:ADVISOR_MODE -eq 'missing' -and $message -notlike '*not found on PATH*') { throw }
    if ($env:ADVISOR_MODE -eq 'invalid-path' -and $message -notlike '*path is invalid*') { throw }
    if ($message -notlike '*submit the draft manually*') { throw }
}
exit 0
""",
                    ADVISOR_MODE=mode,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_explicit_cli_path_is_used_instead_of_path_lookup(self):
        result = self.run_powershell(
            r"""
$ErrorActionPreference = 'Stop'
$global:AdvisorCalls = 0
function global:gh {
    $global:AdvisorCalls++
    $global:LASTEXITCODE = 0
    switch ($global:AdvisorCalls) {
        1 { if ($args[0] -ne 'auth') { throw 'Expected auth preflight.' } }
        2 { '{"data":{"repository":{"issueTypes":{"nodes":[{"id":"task-id","name":"Task"}]}}}}' }
        3 { '{"node_id":"issue-id","html_url":"https://github.com/test-owner/test-repo/issues/42","number":42}' }
        4 { '{"data":{"updateIssue":{"issue":{"number":42}}}}' }
        default { throw 'Unexpected GitHub call.' }
    }
}
$global:MockCli = Get-Command gh
function global:Get-Command {
    param($Name, $CommandType, $ErrorAction)
    if ($Name -ne $env:ADVISOR_GH_PATH -or $CommandType -ne 'Application') {
        throw 'Explicit executable path must take precedence over PATH.'
    }
    return $global:MockCli
}
& $env:ADVISOR_SCRIPT -Title 'Approved draft' -Body 'Body' -Repo 'test-owner/test-repo' -GhPath $env:ADVISOR_GH_PATH
if ($global:AdvisorCalls -ne 4) { throw 'Resolved command was not used for every call.' }
""",
            ADVISOR_GH_PATH=sys.executable,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Extensibility request 42", result.stdout)

    @unittest.skipUnless(os.name == "nt", "Windows install-location fallback")
    def test_windows_cli_install_is_found_without_path_change(self):
        result = self.run_powershell(
            r"""
$ErrorActionPreference = 'Stop'
$global:AdvisorCalls = 0
$global:ExpectedCli = Join-Path $env:ProgramFiles 'GitHub CLI\gh.exe'
function global:gh {
    $global:AdvisorCalls++
    $global:LASTEXITCODE = 1
}
$global:MockCli = Get-Command gh
function global:Get-Command {
    param($Name, $CommandType, $ErrorAction)
    if ($Name -eq 'gh') { return $null }
    if ($Name -ne $global:ExpectedCli -or $CommandType -ne 'Application') {
        throw 'Unexpected fallback location.'
    }
    return $global:MockCli
}
function global:Test-Path {
    param($LiteralPath, $PathType)
    return $LiteralPath -eq $global:ExpectedCli
}
$oldPath = $env:PATH
try {
    & $env:ADVISOR_SCRIPT -Title 'Approved draft' -Body 'Body' -Repo 'test-owner/test-repo'
    throw 'Expected mocked authentication failure.'
} catch {
    if ($_.Exception.Message -notlike '*authentication for GitHub.com is unavailable*') { throw }
}
if ($global:AdvisorCalls -ne 1 -or $env:PATH -ne $oldPath) { throw 'Unexpected calls or PATH modification.' }
exit 0
"""
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_repository_failure_and_partial_submission_have_distinct_guidance(self):
        for mode in ("repository", "type-assignment"):
            with self.subTest(mode=mode):
                result = self.run_powershell(
                    r"""
$ErrorActionPreference = 'Stop'
$global:AdvisorCalls = 0
function global:gh {
    $global:AdvisorCalls++
    $global:LASTEXITCODE = 0
    switch ($global:AdvisorCalls) {
        1 { }
        2 {
            if ($env:ADVISOR_MODE -eq 'repository') { $global:LASTEXITCODE = 1; return }
            '{"data":{"repository":{"issueTypes":{"nodes":[{"id":"task-id","name":"Task"}]}}}}'
        }
        3 { '{"node_id":"issue-id","html_url":"https://github.com/test-owner/test-repo/issues/42","number":42}' }
        4 { $global:LASTEXITCODE = 1 }
        default { throw 'Unexpected retry or call.' }
    }
}
try {
    & $env:ADVISOR_SCRIPT -Title 'Approved draft' -Body 'Body' -Repo 'test-owner/test-repo'
    throw 'Expected failure.'
} catch {
    $message = $_.Exception.Message
    if ($message -like '*auth login*') { throw 'Non-authentication error was misclassified.' }
    if ($env:ADVISOR_MODE -eq 'repository') {
        if ($global:AdvisorCalls -ne 2 -or $message -notlike '*repository access and network*No issue was created*') { throw }
    } else {
        if ($global:AdvisorCalls -ne 4 -or $message -notlike '*https://github.com/test-owner/test-repo/issues/42*Do not create another issue*') { throw }
    }
}
exit 0
""",
                    ADVISOR_MODE=mode,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn("is created.", result.stdout)

    @staticmethod
    def run_powershell(command, **environment):
        return subprocess.run(
            ["pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
            env={**os.environ, "ADVISOR_SCRIPT": str(SCRIPT), **environment},
            text=True,
            capture_output=True,
            timeout=30,
        )


if __name__ == "__main__":
    unittest.main()
