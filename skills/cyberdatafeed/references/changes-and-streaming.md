# Changes and streaming

## Contents

- Reading modes (`GET /v1/changes`)
- Query parameters and response envelope
- Recipe: see the latest changes
- Recipe: sort by publication date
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
| `order` | `oldest` (default) or `newest` first. |
| `sort` | `seq` (default), the order changes reached the feed, or `published`, the date the source gives. |
| `since`, `until` | UTC bounds on `observed_at` as `YYYY-MM-DDTHH:MM:SSZ`. Includes `since`, excludes `until`. |
| `after` | Only changes that come after this `seq`. Default `0`, the start. Works with `order=oldest`. |
| `before` | Only changes that come before this `seq`. Omit to start at the newest. Requires `order=newest`. |
| `limit` | `1` to `100`. Default `100`. |
| Filters | Shared filters: `min_tier`, `exploited_only`, `ransomware_only`, `epss_min`, `product`, `source`, `layer`. |

Response fields beside `changes[]`:

| Field | Meaning |
| --- | --- |
| `has_more` | Whether another matching page exists. |
| `next` | Cursor for the next page. With `order=newest` or `sort=published`, `null` on the last page. |
| `head` | Newest `seq` in the feed when answered, whether or not it matches your filters. |

## Recipe: see the latest changes

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -H "Authorization: Bearer $KEY" \
  "https://api.cyberdatafeed.com/v1/changes?order=newest&min_tier=high&limit=25"
```

- While `has_more` is `true`, repeat with `before=<next>`. New arrivals while you page do not shift or duplicate items.
- To transition to continuous polling from this point, save `head` from the first page and follow the stream with `after=<head>` (omitting `order=newest`).

## Recipe: sort by publication date

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -H "Authorization: Bearer $KEY" \
  "https://api.cyberdatafeed.com/v1/changes?sort=published&order=newest&limit=25"
```

- Page with `before=<next>` (`order=newest`) or `after=<next>` (`order=oldest`) until `next` is `null`.
- A date without a time counts as midnight UTC. Reports whose source gives no date come last in both orders, including those where `published.meaning` is `cve_record_published`.
- An edit keeps its report's publication date. To see new edits first, omit `sort`.
- `since` and `until` still limit `observed_at`.
- Use this sort for reading. To receive every change, follow the stream without `sort`.

## Recipe: report today's serious vulnerabilities

1. Pick a timezone and convert the local day's start (inclusive) and end (exclusive) to UTC. Example for December 28, 2026 in Toronto (`UTC-5`):

   ```sh
   KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
   curl -sS -H "Authorization: Bearer $KEY" \
     "https://api.cyberdatafeed.com/v1/changes?order=newest&since=2026-12-28T05:00:00Z&until=2026-12-29T05:00:00Z&layer=existence&min_tier=high"
   ```

2. Page with `before=<next>` while `has_more` is `true`.
3. Keep `kind: "first_seen"` for new reports; report `revised`, `withdrawn`, and `reinstated` separately.
4. Several sources can report the same vulnerability. Group results by the CVEs in `advisory.identifiers` (a report may name many CVEs or none; when `truncated[]` names `advisory.identifiers`, `identifier_count` has the full number and `/v1/advisories/{id}` has them all).
5. Read `advisory.triage.tier_matches` for the ratings behind each match, and cite `advisory.url`.
6. Check `advisory.published` when the user specifically asks what was *published* today (`first_seen` means new to that source in CyberDataFeed).

## Recipe: follow the stream continuously

- Omit `order` (defaults to `oldest`).
- Save `next` after **every** response — including an empty one — and pass it as `after` on the next poll.
- Keep the exact same filter parameters: a cursor is only valid for the filters it came from.
- For a fixed snapshot across pages, save `head` from page 1 and ignore any change with `seq > head`.

## Recipe: start watching a product

`GET /v1/advisories` returns the current version of each report. It accepts the same filters as `/v1/changes` (without `since` or `until`).

- **Every report once:** page with `cursor=<next>` until `next` is `null`.
- **Newest first:** send `order=newest` and page with `before=<next>`. Reports that were already there when CyberDataFeed added their source come last, with `baseline: true`.

To watch a product without missing changes between the initial snapshot and live polling:

1. Find the product ID via `GET /v1/products?q=<name>`. The project itself comes first.
2. Request `GET /v1/advisories?product=<id>` (omit `min_tier` if you want unrated reports too) and save `changes_cursor` from the **first** page.
3. Page through the remaining advisories with `cursor=<next>` until `next` is `null`.
4. Switch to `GET /v1/changes?product=<id>&after=<changes_cursor>` with the exact same filters.

## Change fields and noise handling

| Field | Meaning |
| --- | --- |
| `id` | Event ID. Use it to deduplicate. |
| `seq` | Monotonic position in the stream. |
| `kind` | `first_seen`, `revised`, `withdrawn`, or `reinstated`. |
| `observed_at` | When CyberDataFeed saw this version at the source. |
| `available_at` | When the change was saved. |
| `advisory` | Current report after the change. |
| `changed[]` | What an edit changed: `field`, `before`, `after`, and `partial` (true when only the part that differs is shown). Empty for `first_seen`, and for a report already withdrawn when first seen. |
| `previous_products[]` | Products before the edit (product filters match these too). |
| `truncated[]` | Fields shortened to keep the change under 16 KB. `GET /v1/advisories/{id}` has the whole report. |
| `stream` | Always `official`. |

Important semantics:

- **Not emitted as changes:** baselines (records already present when a source was added), bulk imports, assessment-only updates such as a daily EPSS refresh, and reports saved again with only a new date, credit, or other bookkeeping.
- **CVE List edits** outside the fields CyberDataFeed extracts are named by their path in the official record, such as `containers.cna.descriptions`.
- **Monthly rollups** (Microsoft, Android, Oracle): a change covers only the CVEs that the edit added, removed, or altered. `advisory.identifiers` lists them, and `triage` and the filters use nothing else. For Microsoft, `changed[]` uses fields such as `vulnerabilities.added` and `vulnerabilities.cvss`. Rollups name no products, so follow a Microsoft product by its ID.

## Query timeout (HTTP 503)

A request that takes longer than **3 seconds** returns HTTP 503 with no data and no cursor. It counts toward your day.

- **With `Retry-After`:** the API was busy. Wait that many seconds and send the same request. Sending requests one at a time avoids it.
- **When `detail` mentions the time limit:** the same request would fail again. Shorten the `since`/`until` window, lower `limit`, or ask for fewer products, then continue from the same cursor.
- **Otherwise:** part of the data is unavailable. Try again in a few minutes.
