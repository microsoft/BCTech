# Changelog

## 0.1.0

- Make drafting independent of submission tools; resolve GitHub CLI outside PATH,
  support an explicit executable path, and report authentication and partial
  submission failures without prompting unnecessary installation.
- Package the BC Extensibility Advisor with its knowledge, templates, and
  submission helper as an Agent Plugins 1.0 plugin.
- Publish the plugin through the bctech marketplace catalog.
- Add Claude Code marketplace and plugin manifests that reuse the same skill
  folder, with checks keeping both clients' metadata in sync.
- Resolve supporting files from the installed skill directory and explicitly
  target GitHub.com for approved submissions.
