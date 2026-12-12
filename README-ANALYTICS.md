# Active Youth Lab v2.2 — Research Analytics

This overlay adds `docs/analytics.html` and links it in the main navigation. It also extends the existing Pages workflow's validation step with the analytics tests. ORCID/Crossref sync logic, secret and schedule remain unchanged. The package intentionally excludes `docs/publications-data.js` and `docs/orcid-status.js` so the current publication history and synchronization status cannot be overwritten by extraction.

## Installation (Windows)

1. In the existing `D:\web\Active_Youth_Lab` Git repository, run `git pull --ff-only origin main` before extracting the archive. If it fails, stop.
2. Extract the ZIP to the repository root, preserving the folders `docs`, `scripts`, and `.github`. It updates the existing HTML navigation and site stylesheet. Review `git status` and `git diff` before committing. Only stage the intended updated files, not ZIPs or private materials.
3. If Node.js is installed locally, run `node --test scripts/test_analytics.cjs`. The Pages workflow also runs these tests.
4. Commit and push the changed files to `main`. The current GitHub Actions workflow deploys them without performing an extra ORCID retrieval on a push. Verify the build and deploy jobs, then open `/active-youth-lab/analytics.html`.

## Dashboard

- Filter by researcher, inclusive year range and publication type. Click a year to select it, or a network node to select a researcher. Reset restores the full catalogue.
- Four summary metrics; publication counts by year; publication types; top ten article outlets; full-count researcher table; DOI coverage; profile-level ORCID status; co-authorship network with clickable pair list and links to shared publications; CSV export of filtered records.
- Every total uses unique catalogue IDs. Individual counts and co-authorship edges use full counting, with each linked researcher counted once per record. A multi-member work contributes to several pair edges but only once to the total. Article outlets use normalized titles, not ISSN-based journal identity. No inferred citations, h-index, impact factors or claims about research quality.
- Coverage depends on the catalogue; zero is not proof of no career publications. All displayed values recompute when the data file changes. ORCID metadata gaps and identity checks are not changed in this release.

## Validation

Six Node unit tests, syntax checks, and Chromium DOM interaction tests using the original 39-record catalogue. Browser testing used inline copies of the same HTML/CSS/JS because direct navigation is unavailable in the test environment; live site deployment and its 76-record view must be confirmed after installation. The original HTML and site CSS matched the corresponding repository blob hashes at preparation time.
