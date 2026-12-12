# Active Youth Lab 2.2.1 — verified DOI supplement

This targeted overlay adds four manually verified DOI candidates for Milorad Jakšić and ten for Selçuk Akpınar. Evidence URLs are stored in `scripts/verified_dois.json`. It does not claim that these are their complete or latest bibliographies. The ORCID IDs and schedule are unchanged.

After updating the repository, run the existing GitHub workflow with `sync_orcid` enabled. The script retrieves Crossref citation metadata, validates the DOI and full author name before creating or linking a record, and merges by normalized DOI while preserving existing IDs and records. A name mismatch, missing metadata or unsupported publication type is reported rather than guessed. Verified DOI entries are kept separate from ORCID retrieval statistics. A subsequent run retries unresolved entries. No OpenAlex live integration is included in this overlay.

The profile displays up to ten items across the ORCID list and supplementary list. The full catalogue retains all imported publications. Dates come from Crossref for new supplemental entries. The current bibliography and ORCID status are deliberately excluded from this ZIP. No secret changes required.

Local tests: four existing synchronization tests and two new tests (idempotent merge and rejection of a different author); JavaScript syntax check. Live API execution and resulting imports are not yet verified.
