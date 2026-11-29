# Engineering rules

- Read-only GitHub access; no mutations from the exporter.
- No secrets, private repo inventory, or commit messages in Git or metric labels.
- Unknown and stale data must not be treated as zero or fresh.
- Run python -m unittest discover -s tests before merging. Avoid hosted Actions for routine checks until explicitly enabled.
- Keep the care score transparent; inactive projects are not neglected by default.
