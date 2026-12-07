# Contributing

## Release documentation policy

Every code, behavior, configuration, packaging, or documentation change must
update the repository's release documentation before it is merged:

1. Add the change to the `## [Unreleased]` section of `CHANGELOG.md`.
2. Use the categories `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, and
   `Security` as applicable.
3. Before tagging a release, replace `Unreleased` with the new semantic version
   and date, and add the comparison link at the bottom of the changelog.
4. Add `release-notes/v<version>.md` with highlights, upgrade or migration
   notes, and validation performed.
5. Ensure the manifest version, changelog version, release-notes file, tag, and
   GitHub release all match.

The release workflow intentionally fails when the tagged release-notes file or
the matching changelog heading is missing. Documentation-only and CI-only
releases must still document what changed.

## Validation

Run `pytest -q` before submitting a pull request. Changes to integration
metadata, translations, or packaging must also pass Hassfest and HACS
validation.
