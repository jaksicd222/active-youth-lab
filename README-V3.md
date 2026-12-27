# Active Youth Lab 3.0 — research identity and institutional portal

This development branch introduces a research-identity homepage and an independently readable, printable institutional research profile at `docs/lab-profile.html`. It retains existing catalogue data, ORCID synchronization, bibliographic tools, analytics, news, team CV pages and student access. No change is made to the production deployment workflow. GitHub Pages continues to deploy from `main`.

## Review before release

- Leadership: the proposed AYL 3.0 structure designates Prof. Dr. Damjan Jakšić as Principal Investigator (PI), with Prof. Dr. Višnja Đorđić retaining the Research Lead role. Confirm formal institutional recognition and authority to apply for external programmes before release. AYL is presented as a university-based group, not a separate university, accredited entity or legal organization.
- Institutional affiliation: link the faculty's official website and staff profile. If applicable, request an authorized institutional page confirming the lab and its leadership. Do not publish an unapproved affiliation or a certificate.
- Research evidence: the institutional profile lists eight selected published works with independently checkable DOI links. These are research contributions by members, not asserted to be AYL-funded projects.
- Verify directory entries and contact addresses with their owners; external collaborators retain their own institutions.
- Keep the public portal in English for international academic audiences. The new Open Science and AI section remains a development proposal until adopted.
- Review ethics and access arrangements before linking any unpublished research data.

## Domain and mail readiness

The branch does not hardcode or imply ownership of a new domain or uncreated email addresses. Until an approved domain is available, the existing faculty and lab addresses remain authoritative for the research profile.

1. Confirm the registrant and the institution's approval. Prefer an institution-managed academic subdomain, or a separately registered domain with appropriate authorization and eligibility.
2. Register the agreed name and retain institutional control of the DNS and renewal account.
3. Configure DNS and hosting with HTTPS. Add the real canonical URL, sitemap and any deployment-specific CNAME only after domain ownership and hosting validation.
4. Establish email hosting, MX, SPF, DKIM and DMARC; use individually assigned accounts or authorized aliases for real members. Keep personal and institutional addresses clearly distinguished.
5. Test inbound/outbound mail and verify domain ownership and address delivery; retain existing university emails as primary evidence of academic affiliation where appropriate.
6. Have authorized institutional staff review the revised portal; then merge this branch and deploy. A domain or mail address alone does not establish academic status, research affiliation or eligibility for an external programme.

## Data and build

- `docs/index.html`: integrated 3.0 portal.
- `docs/ayl-v3.css`, `docs/ayl-v3.js`: 3.0 styles and browser-local interactions.
- `docs/lab-profile.html`: factual, directly linkable institutional profile.
- `docs/publications-data.js`: existing canonical publication dataset. No duplicate dataset or changes to synchronization.
- Existing original secondary pages remain accessible from the redesigned interface.
- Run the existing test suite before merging, and check the new JavaScript with `node --check docs/ayl-v3.js`.

The 3.0 portal is a development version. No external application is submitted, no mail account is created and no public domain is registered by this code.
