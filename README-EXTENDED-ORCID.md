# Active Youth Lab v2.2.2: Extended ORCID Synchronization

## Upgrade
Apply this overlay on top of v2.2.1 after `git pull --ff-only origin main`.
The package contains code and tests only, not `publications-data.js`, `orcid-status.js`, `verified_dois.json`, or any secrets. Existing publication IDs, links and records are retained. The twice-monthly schedule is unchanged (1st and 16th at 06:23 UTC).

After pushing, manually dispatch the existing **Active Youth Lab Pages and ORCID** workflow with `sync_orcid` enabled. The ordinary push deploys code but does not fetch ORCID data. Inspect the synchronization logs, catalogue and profiles. No token change is necessary.

## Import and deduplication
- Up to ten dated, eligible publication groups per researcher, across DOI and non-DOI sources together. Supported types are journal articles, reviews, conference papers, books, chapters, sections and journal issues. Undated, future-year and other work types are excluded.
- DOI first; WoS accession (`wosuid`, `WOS:`) second; profile-scoped ORCID put-code for records without either. Only self identifiers qualify. Crossref enriches DOI records; public ORCID work detail is used for no-DOI records or when Crossref fails.
- Match stable identifiers, then normalized title, publication year and complete recorded author list. Conflicting or ambiguous stable identifiers are not merged automatically. Different DOIs are not merged merely on title. IDs are never renumbered; existing records are not deleted. Uncertain matches can remain separate and require manual review.
- Bibliographic fields and original citations are preserved from ORCID when available. Structured author names or BibTeX names are used; free-text citations are kept verbatim, not parsed as a guessed author list. Missing/incomplete author lists are visibly flagged. Simple BibTeX fields are parsed, not a full TeX engine. Source URL is validated or a WoS/ORCID link is used. No WoS subscription API is called.
- Existing verified DOI supplement stays active. It can enrich an existing non-DOI record if the conservative match succeeds.
- WoS identifiers are searchable and exported to RIS (AN), BibTeX (note), CSV and text. Analytics CSV includes a WoS column. No artificial DOI is generated.

## Verification
Run `python -m unittest discover -s scripts -p 'test_*.py'` and `node --test scripts/test_analytics.cjs scripts/test_publications.cjs`. These tests use synthetic ORCID/Crossref responses and local JS fixtures. Live API results, actual completeness and browser interactions on the public site still require verification. A full career bibliography would require a separate backfill without the ten-record limit.
