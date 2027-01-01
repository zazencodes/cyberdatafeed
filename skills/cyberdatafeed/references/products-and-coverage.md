# Products and source coverage

## Find product IDs (`GET /v1/products`)

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -H "Authorization: Bearer $KEY" \
  "https://api.cyberdatafeed.com/v1/products?q=GiveWP"
```

- Page through results with `cursor=<next>` until `next` is `null`.
- **The project itself comes first.** Use its `id` as `product`. `previous_ids[]` lists older IDs for the same product, such as `nexcess/givewp` for `liquid-web-stellarwp/givewp`. They still work in every filter.
- Check `vendor`, `name`, and `aliases[]` before you use an ID. Unrelated products can share a name.
- **Linux distribution packages are left out** and counted in `distribution_packages_hidden`. Add `distribution_packages=true` to list them. Each has its own ID, such as `pkg:deb/ubuntu/openssl`.
- A product can still have a second ID when nothing in the records links the two names. Repeat `product=` to follow both.

## Check source health and coverage (`GET /v1/sources`)

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -H "Authorization: Bearer $KEY" \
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

Entries in both arrays have an `id` and `layers`. Only an `id` from `sources[]`, or `cve-list`, works in the `source=` filter.

## Coverage boundaries

- Coverage varies by source. CVE List lookups cover **2025 and 2026 IDs**, known exploited vulnerabilities (CISA KEV), and records modified since collection started.
- Product and alias indexes can lag slightly behind brand-new records.
- **No match means CyberDataFeed does not hold it — never conclude a product is safe from an empty result.** Check `GET /v1/sources` if a specific vendor appears missing or stale.
