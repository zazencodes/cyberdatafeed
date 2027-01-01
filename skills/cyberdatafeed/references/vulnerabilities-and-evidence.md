# Vulnerabilities, advisories, and reading evidence

## Contents

- Look up one vulnerability (`GET /v1/vulnerabilities/{id}`)
- Check many vulnerabilities (`GET /v1/vulnerabilities`)
- Read one advisory and its history (`GET /v1/advisories/{id}`)
- Reading ratings
- Reading exploitation signals
- Reading fixes and affected versions
- Reading timing and ordering
- Reading discussion signals
- Worked example and answer format

## Look up one vulnerability (`GET /v1/vulnerabilities/{id}`)

Accepts a **CVE**, **GHSA**, or **RUSTSEC** ID and returns all evidence CyberDataFeed holds on it.

- An alias that maps to several CVEs returns **HTTP 409** with a `candidates` array. Pick the specific CVE ID from `candidates` and re-request.
- For the revision history of the CVE record itself, request `GET /v1/advisories/cve-list%3A<CVE>` (HTTP 404 there means only the latest version is held). For other source histories, use each `advisories[].id`.

| Field | Meaning |
| --- | --- |
| `url` | The official CVE record, to cite. |
| `assessments[]` | Current severity ratings from every organization. |
| `assessment_history[]` | Dated NVD, Red Hat, Ubuntu, and SUSE observations. An empty `assessments` list means no rating was given at that time. |
| `affected[]` | Affected products and version ranges. |
| `remediations[]` | Microsoft updates (KBs) and builds. |
| `exploitation` | `kev`, `ssvc`, `statements`, `epss`, and `epss_history`. |
| `advisories[]` | Reports from other sources naming this vulnerability. |
| `cve_record` | Official CVE record, or `null` if not held. |
| `advisory_references[]` | Bulletins linked by the CVE record. |
| `timeline` | Earliest supportable publication and observation timestamps, with `caveats`, `confidence`, `basis`, and `reliable_for_ordering`. |
| `discussion` | Aggregate counts and 24h trends from X and Hacker News. |
| `triage` | How this vulnerability matches filter criteria. |

## Check many vulnerabilities (`GET /v1/vulnerabilities`)

Pass **either** `id` **or** `product` (each repeatable up to 100 times):

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -H "Authorization: Bearer $KEY" \
  "https://api.cyberdatafeed.com/v1/vulnerabilities?id=CVE-2026-152575&id=CVE-2026-154269"

curl -sS -H "Authorization: Bearer $KEY" \
  "https://api.cyberdatafeed.com/v1/vulnerabilities?product=liquid-web-stellarwp/givewp&limit=50"
```

- **By `id`:** inspect `missing[]` for IDs not held, `ambiguous[]` for aliases with multiple `candidates`, and `inputs[]` on each item to map back to the IDs you sent.
- **By `product`:** returns CVE List entries in ID order. Page with `cursor=<next>` until `next` is `null` (`limit` 1–100).
- Summary fields per item: `id`, `title`, `url`, `triage`, `affected`, `kev`, `epss`, `updated_at`. Fetch `GET /v1/vulnerabilities/{id}` for full multi-assessor evidence.

## Read one advisory and its history (`GET /v1/advisories/{id}`)

Advisory IDs have the form `source:record` (such as `cve-list:CVE-2026-152575`). **URL-encode the colon** in the path:

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -H "Authorization: Bearer $KEY" \
  "https://api.cyberdatafeed.com/v1/advisories/cve-list%3ACVE-2026-152575"
```

Returns the current report plus `revisions[]` (`revision`, `seq`, `kind`, `observed_at`, `event_id`, `url`, `assessments`, `signals`).

- Compare revisions for the same `assessor`, `subject`, `product`, `scale`, and `version`.
- `kind: "baseline"` means the record already existed when CyberDataFeed began following that source; baselines never appear in `/v1/changes`.
- Lookup-only reports have an empty `revisions[]` array and do not appear in `/v1/advisories` lists, `/v1/changes`, or webhooks.

| Advisory field | Meaning |
| --- | --- |
| `id`, `source`, `url` | Source identifier and primary page to cite. |
| `type` | For example `advisory`, `cve_record`, `signal`, or `advance_notification`. |
| `publisher` | Issuing organization. **Can be `null`.** |
| `reporter`, `role` | Where CyberDataFeed read it and that source's role. |
| `identifiers[]`, `mentions[]` | Vulnerabilities the report is about vs only refers to. Long lists are shortened in lists and `/v1/changes` (`identifier_count` gives the true total; fetch `/v1/advisories/{id}` for all). |
| `published`, `updated` | Source's own dates. **Can be `null`.** |
| `withdrawn_at` | Withdrawal date, or `null` unless provided by the source. |
| `observed_at`, `first_observed_at` | When CyberDataFeed saw this version and the first version. |
| `assessments[]`, `signals[]` | Severity ratings and exploitation evidence in this report. |
| `affected[]` | Affected products and versions. See below. |
| `products[]` | The products it is about, each with an `id` to use in filters. |
| `baseline` | `true` when the report was already there when CyberDataFeed added the source. |
| `triage` | Filter match summary. |

## Reading ratings

- Each item in `assessments[]` is one organization's claim. Quote `assessor`, `scale`, `version` (if present), `score` or `label`, and link `url`.
- `score` and `vector` appear only when provided. `score` can be numeric (CVSS `8`) or text (Drupal `"17/25"`).
- **Never average scores** across assessors, and only compare scores that share the same `scale` and `version`.
- A `null` `assessor` means the rating organization could not be determined; `url` is where it was read, which may differ from who gave it.
- Multiple reports can repeat the same organization's rating — count it once.

## Reading exploitation signals

- `kev`: entry in CISA's Known Exploited Vulnerabilities catalog, or `null`.
- `ssvc`: CISA's SSVC options (`Exploitation`, `Automatable`, `Technical Impact`).
- `statements`: exploitation reported directly by the original publisher.
- `epss` / `epss_history`: 30-day exploitation probability forecast with `epss`, `percentile`, `model`, `score_date`, and `url` (or `null`). Compare EPSS values only within the same `model`.
- **Missing evidence is not evidence of safety.** `kev: null` means it is not in CISA KEV, not that it is unexploited.

## Reading fixes and affected versions

Every `affected[]` entry has the same form, whichever source or endpoint it comes from:

| Field | Meaning |
| --- | --- |
| `product_id` | The ID to use in filters, or `null` when the product can't be identified. |
| `vendor`, `product` | The names the source uses. **Can be `null`.** |
| `range` | Affected versions in the source's own words, or `null`. |
| `fixed[]` | Versions the source says fix it. Empty when it names none. |
| `versions[]`, `default_status`, `unaffected_versions[]` | CVE records only: the official version list. |
| `subject` | The CVE it applies to, when the report covers several. |

- Read `versions` together with `default_status` and each entry's `versionType` and `changes`, comparing versions under the publisher's own scheme.
- `remediations[]` holds Microsoft KBs and builds. Always tell the user to verify at the linked source URL that the fix applies to their exact product/branch.
- Empty fix fields mean no fix was extracted, not that no fix exists.

## Reading timing and ordering

| Question | Field |
| --- | --- |
| When did the source publish it? | `published` |
| When did CyberDataFeed first see it? | `first_observed_at`, or `revisions[0].observed_at` |
| When did CyberDataFeed see this version? | `observed_at` |
| When was the change saved to the feed? | `available_at` |

- `published.precision` is `"day"`, `"second"`, or `"subsecond"`. When `precision` is `"day"`, `published.utc` is `null` and `published.value` holds the date string as published. **Never invent a UTC time.**
- `published.meaning` is `published`, `date_added` (CISA added it to KEV), or `cve_record_published` (the source gives no date, so this is the CVE record's).
- If `published` is `null`, use `updated`, or `first_observed_at` labeled as observation time, not publication time. With `baseline: true`, the report is older than that.
- Before claiming who published first, inspect `timeline.caveats`, `timeline.confidence`, `timeline.basis`, and `timeline.reliable_for_ordering`. `basis: "live"` means CyberDataFeed saw it appear live; `baseline`, `backfill`, and `late` mean it existed before collection started.

## Reading discussion signals

`discussion` contains up to three separate groups. **Report them separately and never add them together:**

- `explicit`: posts naming the vulnerability or linking a known advisory.
- `inferred`: posts matched to this vulnerability with high confidence.
- `related`: posts about a small group of similar vulnerabilities (`groups[]` lists them; engagement is shared across the whole group).

Within each group, `x` and `hacker-news` report distinct `posts`, `people`, source `links`, `engagement` totals, and `trend` (last 24h vs previous 24h). Hacker News `replies` counts direct replies only. Missing groups, platforms, or metrics mean no value is held. Counts come from platform sampling and serve as a guide to attention; raw posts are never returned.

## Worked example and answer format

Example grounded answer from `GET /v1/vulnerabilities/CVE-2026-152575` and `GET /v1/advisories/cve-list%3ACVE-2026-152575`:

> **CVE-2026-152575: cross-site request forgery in the GiveWP plugin for WordPress.** Patchstack rates it High (CVSS 3.1, 8.0). Versions before 4.21.1.1 are affected; update to 4.21.1.1 or later.
>
> On December 28, CISA-ADP recorded SSVC Exploitation: none (Automatable: no, Technical Impact: total). It is not in CISA KEV. EPSS estimated a 0.3% chance of exploitation in the next 30 days on December 30. Patchstack's rating has not changed since first observed on December 27.
>
> Sources: [CVE record](https://www.cve.org/CVERecord?id=CVE-2026-152575), [EPSS](https://api.first.org/data/v1/epss?cve=CVE-2026-152575&date=2026-12-30)
