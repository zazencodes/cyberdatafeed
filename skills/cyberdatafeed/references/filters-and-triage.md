# Filters and triage

## Shared filters

`/v1/changes`, `/v1/advisories`, and `POST /v1/webhooks` share the same filters.

- **Different filters combine with AND.**
- **Repeat `product` or `source` for OR** (or pass JSON arrays in webhook `filters`).
- Unknown query parameters return HTTP 400.

| Filter | Matches |
| --- | --- |
| `min_tier` | `info`, `low`, `medium`, `high`, or `critical`, and any higher tier. |
| `exploited_only=true` | CISA KEV, active exploitation in CISA SSVC, or an exploitation statement from the original publisher. |
| `ransomware_only=true` | Known ransomware use in CISA KEV. |
| `epss_min=0.1` | EPSS probability `>= 0.1` (10%). Range `0` to `1`. |
| `product` | Product ID from `GET /v1/products`. Repeat to match any of several. Matches every source's reports, including one that names only a CVE of that product. |
| `source` | Source ID from `sources[]` in `GET /v1/sources`, or `cve-list`. Repeat to match any of several. |
| `layer` | `existence` or `assessment`. Discussion is available on single vulnerability lookups (`GET /v1/vulnerabilities/{id}`) only. |

**Unrated records:** `min_tier` excludes reports that no organization has rated yet. Omit `min_tier` when you want brand-new disclosures awaiting a rating.

## Interpreting `triage`

`triage` explains why a record matched a filter. Treat it as a search aid and base conclusions on the underlying attributed claims.

| Field | Meaning |
| --- | --- |
| `max_tier` | Highest mapped rating found, or `null` if none maps to a tier. |
| `tier_range` | Lowest and highest mapped tiers (may come from different products, CVEs, or assessors). |
| `tier_matches[]` | Ratings backing `max_tier`. |
| `exploited`, `exploitation_sources[]`, `exploitation_evidence[]` | Whether, where, and why the record counts as exploited. |
| `ransomware_known` | Whether CISA KEV lists known ransomware use. |
| `epss_max`, `epss_matches[]` | Highest EPSS forecast (`epss_max` is `null` when none exists). |
| `linked_refreshed_at` | When linked ratings across CVEs in a multi-CVE report were last merged. `null` for a report saved since. |

**Multi-CVE reports:** an advisory naming several CVEs can match on the rating of *any* CVE it names. Check `subject` on each claim in `triage` to tell whether it applies to one CVE or the whole advisory. Monthly rollups are the exception: only a change to one is rated, and only by the CVEs that the edit touched.

## Severity-to-tier mapping

| Tier | CVSS score | Source labels |
| --- | --- | --- |
| `critical` | `9.0` to `10` | Critical, Highly Critical, H/H |
| `high` | `7.0` to `8.9` | High, Important, M/H |
| `medium` | `4.0` to `6.9` | Medium, Moderate, Moderately Critical, M/M |
| `low` | `0.1` to `3.9` | Low, Less Critical, L/M, L/L |
| `info` | `0` | Informational, Info, None, Not Critical |

Other vendor labels remain visible in `assessments[]` and never match `min_tier`.
