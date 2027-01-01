# Plans, rate limits, and errors

## Plans and rate limits

Every plan reads the exact same vulnerability data across all three layers.

| Limit | Free | Pro | Max |
| --- | ---: | ---: | ---: |
| Requests per UTC day | 100 | 10,000 | 100,000 |
| Requests per minute | 10 | 120 | 300 |
| Requests at once, after a pause (burst) | 10 | 60 | 120 |
| Active keys | 3 | 5 | 25 |
| Active webhooks | None | 10 | 50 |

Quota rules:

- All keys on an account share the same rate limits and webhooks, so creating a replacement key and revoking the old one causes zero downtime.
- `GET /v1/latest` needs no key and uses no quota. Its own limit is 30 requests an hour for each IP address, and its list changes once an hour.
- Every authenticated request counts toward the daily UTC limit — including `GET /` and requests that return an error. Requests rejected by the per-minute limit do **not** count toward the daily limit.
- Daily quota headers on responses:
  - `X-RateLimit-Limit` — daily request allowance.
  - `X-RateLimit-Remaining` — requests left in the current UTC day.
  - `X-RateLimit-Reset` — UTC midnight reset time in Unix seconds.

## Errors

Error responses use `Content-Type: application/problem+json` with a `detail` string explaining what went wrong:

```json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Unknown query parameter: foo"
}
```

| Status | Meaning | What to do |
| --- | --- | --- |
| `400` | Invalid parameter or request body (including unknown query parameters) | Read `detail` and fix the request. |
| `401` | Key is missing, mistyped, or revoked | Say whether you used `CYBERDATAFEED_KEY` or the saved key, then stop. See "When a key is rejected" in SKILL.md. |
| `403` | Plan does not include this feature (for example, webhooks on Free) or plan limit reached | Read `detail`; upgrade plan or free a slot. |
| `404` | Record not found | Check the ID (and URL-encode `:` in advisory IDs). Coverage may not include that record. |
| `409` | Alias points to multiple CVEs | Inspect `candidates` in the JSON body and look up the specific CVE ID(s). |
| `429` | Rate limit reached | Wait `Retry-After` seconds. If the body includes `reset_at`, the daily UTC limit is exhausted. |
| `503` | Query exceeded 3-second time limit, API is busy, or data unavailable | If `Retry-After` is set, wait that long and repeat the request. If `detail` mentions the time limit, narrow the `since`/`until` window or `limit` first. |
| `500` | Server-side failure | Retry with backoff later. |
