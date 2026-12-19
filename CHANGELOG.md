# Changelog

## 0.1.1 (unreleased)

- Skip zero-byte usage records when choosing workloads to pause or close.
- Reject empty string match patterns that could classify every process with a
  known signal, and reject non-string patterns before matching.
- Ignore non-finite and negative counter samples before aggregation so they
  cannot corrupt valid memory measurements.
- Propagate failed detector commands instead of treating their output as a
  successful snapshot. Stop suppressing PowerShell counter errors.
- Document the implemented planning library and Windows reader, including
  missing execution adapters, available process metadata and adapter limits.
- Add a runnable synthetic planning example and include it in source
  distributions. Run it in CI with read-only repository permissions.
