## Summary

<!-- Describe the change and its user-visible effect. -->

## Related issue

<!-- Link an issue, or write "N/A". -->

## Verification

- [ ] `python -m ruff check app.py src tests`
- [ ] `python -m black --check app.py src tests`
- [ ] `python -m pytest`

## Checklist

- [ ] Documentation is updated where needed.
- [ ] Tests cover behavior changes.
- [ ] Sample data is synthetic and safe to publish.
- [ ] No secrets, real telemetry, or unrelated generated files are included.
