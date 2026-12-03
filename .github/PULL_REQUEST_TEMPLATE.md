## Summary / 修改说明

- Describe what changed and why / 简述修改内容与动机。

## Scope / 影响范围

- [ ] Focus trees / Events / Decisions (`mod/common/`, `mod/events/`)
- [ ] Automation Hub (`DHGE_auto_*`)
- [ ] AI Overhaul (`DHGE_ai_*`)
- [ ] UI & Localization (`mod/interface/`, `mod/localisation/`)
- [ ] Tools / Documentation (`tools/`, `docs/`)

## Verification / 自检清单

- [ ] `python -X utf8 tools/test_tools.py` passed (`exit 0`)
- [ ] `python -X utf8 tools/ci_public_lint.py` passed (`exit 0`)
- [ ] `python -X utf8 tools/check_mod.py` passed locally with `errors=0, warnings=0` (when DH base files are present)
- [ ] Both `english` and `simp_chinese` localization keys are 100% aligned
