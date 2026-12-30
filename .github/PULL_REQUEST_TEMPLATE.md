## Summary
Briefly describe what this pull request changes and why.

## Type of change
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation update
- [ ] Refactor / maintenance

## Checklist
- [ ] `python -m compileall -q bizdocgen demo_project` passes with no errors
- [ ] Verified changes against `demo_project/` (if applicable)
- [ ] No hardcoded personal paths or secrets (`config.json`, API keys) are included
- [ ] All Antigravity agents remain strictly read-only (`deny("*")`, `allow("finish")`)
- [ ] Updated `README.md` or docs if behavior/CLI flags changed
