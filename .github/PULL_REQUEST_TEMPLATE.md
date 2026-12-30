## Summary

What changed and why? Link any related issue (`Closes #...`).

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] Documentation / tooling
- [ ] Refactor (no behavior change)

## Checklist

- [ ] I used a feature/fix branch based on `dev` and targeted `dev` (or `main` for a release)
- [ ] No secrets, `.env`, database files, or private user data are included
- [ ] `.env.example` and docs updated if configuration changed
- [ ] Added/updated tests for behavior changes
- [ ] Ran local checks and report results below

## Verification

```text
python -m compileall -q bot tests run.py
python -m ruff check .
python -m pytest -q
```

Results / manual test notes:

-
