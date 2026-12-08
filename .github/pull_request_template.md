## Summary

Which Open HVAC module changes, and why?

## Checklist

- [ ] I used a feature branch and did not edit download branches.
- [ ] No credentials, customer data or private device identifiers are committed.
- [ ] I updated the module catalog and documentation if distribution changed.
- [ ] Read-only operation and hardware interlocks are preserved.
- [ ] I documented exact supported hardware/firmware and physical validation.
- [ ] Local tests and package ZIP checks pass (or limitations are described).

## Tests and hardware

Include relevant test output and clearly distinguish simulator tests
from validation on physical equipment.

## Evidence and review

- Exact model, firmware, upstream commit/document:
- Tests actually run (commands and results):
- Physical observations (redacted log, expected vs actual, or not tested):

- [ ] I have reviewed and can explain the submitted code.
- [ ] New compatibility claims are tied to evidence, not just model names.
- [ ] Third-party code includes required attribution and license notices.
- [ ] Failure and disconnect paths are covered.

For write changes, give the allowlist, limits, acknowledgement and readback
behavior, uncertainty handling, and supervised restoration evidence if available.
Do not describe simulator results as hardware tests.

## Rollback

Describe how to revert the change without affecting working HVAC systems.
