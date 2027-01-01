# Changes and streaming

## Contents

- Reading modes (`GET /v1/changes`)
- Query parameters and response envelope
- Recipe: see the latest changes
- Recipe: report today's serious vulnerabilities
- Recipe: follow the stream continuously
- Recipe: start watching a product (`GET /v1/advisories` to `GET /v1/changes`)
- Change fields and noise handling
- Query timeout (HTTP 503)

## Reading modes (`GET /v1/changes`)

| Goal | Send | Next page |
| --- | --- | --- |
| See what is new right now | `order=newest` | `before=<next>` (toward older changes) |
| Receive every change, once | `after=<next>` from your last read (`order=oldest`, default) | `after=<next>` (toward newer changes) |

## Query parameters and response envelope

| Parameter | Meaning |
| --- | --- |
| `order` | `oldest` (default) or `newest` first, by `seq`. |
| `since`, `until` | UTC bounds on `observed_at` as `YYYY-MM-DDTHH:MM:SSZ`. Includes `since`, excludes `until`. |
| `after` | Only changes with a higher `seq`. Default `0`. Works with `order=oldest`. |
| `before` | Only changes with a lower `seq`. Omit to start at the newest. Requires `order=newest`. |
| `limit` | `1` to `100`. Default `100`. |
| Filters | Shared filters: `min_tier`, `exploited_only`, `ransomware_only`, `epss_min`, `product`, `source`, `layer`. |

Response fields beside `changes[]`:

| Field | Meaning |
| --- | --- |
| `has_more` | Whether another matching page exists. |
| `next` | Cursor for the next page. With `order=newest`, `null` on the last page. |
| `head` | Newest `seq` in the feed when answered, whether or not it matches your filters. |

## Recipe: see the latest changes

```sh
curl -sS -H "Authorization: Bearer $CYBERDATAFEED_KEY" \
  "https://api.cyberdatafeed.com/v1/changes?order=newest&min_tier=high&limit=25"
```

- While `has_more` is `true`, repeat with `before=<next>`. New arrivals while you page do not shift or duplicate items.
- To transition to continuous polling from this point, save `head` from the first page and follow the stream with `after=<head>` (omitting `order=newest`).

## Recipe: report today's serious vulnerabilities

1. Pick a timezone and convert the local day's start (inclusive) and end (exclusive) to UTC. Example for December 28, 2026 in Toronto (`UTC-5`):

   ```sh
   curl -sS -H "Authorization: Bearer $CYBERDATAFEED_KEY" \
     "https://api.cyberdatafeed.com/v1/changes?order=newest&since=2026-12-28T05:00:00Z&until=2026-12-29T05:00:00Z&layer=existence&min_tier=high"
   ```

2. Page with `before=<next>` while `has_more` is `true`.
3. Keep `kind: "first_seen"` for new reports; report `revised`, `withdrawn`, and `reinstated` separately.
4. Several sources can report the same vulnerability. Group results by the CVEs in `advisory.identifiers` (a report may name many CVEs or none; in lists/changes `identifiers` stops at 20 entries — check `identifier_count` and fetch `/v1/advisories/{id}` if truncated).
5. Read `advisory.triage.tier_matches` for the ratings behind each match, and cite `advisory.url`.
6. Check `advisory.published` when the user specifically asks what was *published* today (`first_seen` means new to that source in CyberDataFeed).

## Recipe: follow the stream continuously

- Omit `order` (defaults to `oldest`).
- Save `next` after **every** response — including an empty one — and pass it as `after` on the next poll.
- Keep the exact same filter parameters: a cursor is only valid for the filters it came from.
- For a fixed snapshot across pages, save `head` from page 1 and ignore any change with `seq > head`.

## Recipe: start watching a product

`GET /v1/advisories` returns the current version of each report. It accepts the same filters as `/v1/changes` (without `order`, `since`, or `until`) and pages via `cursor=<next>` until `next` is `null`.

To watch a product without missing changes between the initial snapshot and live polling:

1. Find all product IDs via `GET /v1/products?q=<name>`.
2. Request `GET /v1/advisories?product=<id1>&product=<id2>` (omit `min_tier` if you want unrated reports too) and save `changes_cursor` from the **first** page.
3. Page through the remaining advisories with `cursor=<next>` until `next` is `null`.
4. Switch to `GET /v1/changes?product=<id1>&product=<id2>&after=<changes_cursor>` with the exact same filters.

## Change fields and noise handling

| Field | Meaning |
| --- | --- |
| `id` | Event ID. Use it to deduplicate. |
| `seq` | Monotonic position in the stream. |
| `kind` | `first_seen`, `revised`, `withdrawn`, or `reinstated`. |
| `observed_at` | When CyberDataFeed saw this version at the source. |
| `available_at` | When the change was saved. |
| `advisory` | Current report after the change. |
| `changed[]` | Edited fields with `field`, `before`, and `after`. Empty if no earlier version is held. |
| `previous_products[]` | Products before the edit (product filters match these too). |
| `stream` | Always `official`. |

Important semantics:

- **Not emitted as changes:** baselines (records already present when a source was added), bulk imports, and assessment-only updates such as a daily EPSS refresh.
- **`record.source_hash`:** for CVE List records, `record.source_hash` changes on any upstream edit, including unextracted fields like CPE ranges or CWE. Check `advisory.url` when only `source_hash` changed (or if `changed[]` is empty on a revision).
- **Multi-CVE rollups:** a `revised` monthly rollup (for example, Microsoft Security Updates) can match `exploited_only`, `epss_min`, or `min_tier` because of older CVEs listed in the same document. Inspect `changed[]`, `advisory.identifiers`, and `advisory.triage.tier_matches[].subject` before treating it as a new critical event.

## Query timeout (HTTP 503)

A `/v1/changes` request that takes longer than **3 seconds** returns HTTP 503 with no data and no cursor.

- Do **not** blindly retry the exact same wide query.
- Shorten the `since`/`until` window (for example, from 7 days to 24 hours or 6 hours) and step the window forward, or reduce `limit`.
- If `Retry-After` is present, wait that many seconds before retrying.
