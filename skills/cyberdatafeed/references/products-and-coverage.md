# Products and source coverage

## Find product IDs (`GET /v1/products`)

```sh
curl -sS -H "Authorization: Bearer $CYBERDATAFEED_KEY" \
  "https://api.cyberdatafeed.com/v1/products?q=GiveWP"
```

- Page through results with `cursor=<next>` until `next` is `null`.
- **One product can have several IDs** because different sources name vendors differently. For example:
  - `q=GiveWP` returns `liquid-web-stellarwp/givewp`, `givewp`, `nexcess/givewp`, and others.
  - `q=openssl` can return both `openssl/openssl` (OpenSSL / KEV) and `openssl-projects/openssl-library` (CVE List).
  - `q=chrome` can span browser and component IDs (`google/chrome`, `google/chrome-blink`, etc.).
- **Filter out unrelated distro packages when watching an upstream project.** Broad queries like `q=python` or `q=ubuntu` may include many downstream distribution packages (`pkg:rpm/...`, `pkg:deb/...`). Inspect `vendor`, `name`, and `aliases` on each candidate and pick all IDs that genuinely match what the user runs.
- **Repeat `product=` in every filter query** (`/v1/changes`, `/v1/advisories`, `/v1/vulnerabilities`, or webhook `filters.product[]`) for every matching ID so you do not miss advisories from one source while seeing another.

## Check source health and coverage (`GET /v1/sources`)

```sh
curl -sS -H "Authorization: Bearer $CYBERDATAFEED_KEY" \
  "https://api.cyberdatafeed.com/v1/sources"
```

Returns two arrays:

- `sources[]`: scheduled feeds CyberDataFeed polls.
- `enrichment[]`: datasets added to vulnerability lookups (check `error` and `last_success` where present).

| Field (`sources[]`) | Meaning |
| --- | --- |
| `status` | `ok`, `stale` (checks overdue), `failed` (last check failed), `pending` (not checked yet), or `retired`. |
| `interval_seconds` | Scheduled polling interval. |
| `last_success`, `last_check` | UTC timestamps, or `null` before the first check. |
| `gaps[]` | Missed collection periods, each with a reason. |

Use any source's ID (plus `cve-list`) in the `source=` filter.

## Coverage boundaries

- Coverage varies by source. CVE List lookups cover **2025 and 2026 IDs**, known exploited vulnerabilities (CISA KEV), and records modified since collection started.
- Product and alias indexes can lag slightly behind brand-new records.
- **No match means CyberDataFeed does not hold it — never conclude a product is safe from an empty result.** Check `GET /v1/sources` if a specific vendor appears missing or stale.
