# Webhooks

## Contents

- Plan requirement and endpoints
- Create a webhook (`POST /v1/webhooks`)
- Verify and accept a delivery (Standard Webhooks)
- Recover missed changes from a paused webhook

## Plan requirement and endpoints

Webhooks require a **Pro** (up to 10 active) or **Max** (up to 50 active) plan. On Free, webhook endpoints return **HTTP 403**.

| Request | Result |
| --- | --- |
| `POST /v1/webhooks` | Create a webhook; returns `id`, one-time `secret`, and initial `last_seq`. |
| `GET /v1/webhooks` | List your webhooks with `status` and `last_error`. |
| `GET /v1/webhooks/{id}/deliveries` | The 50 most recent delivery attempts. |
| `DELETE /v1/webhooks/{id}` | Remove the webhook and its delivery history. |

Times in webhook and delivery records are **Unix seconds**. All keys on an account share the same webhooks, so rotating API keys does not interrupt deliveries.

## Create a webhook (`POST /v1/webhooks`)

```sh
KEY="${CYBERDATAFEED_KEY:-$(cat ~/.config/cyberdatafeed/key)}"
curl -sS -X POST \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.org/hook", "filters": {"min_tier": "high", "product": ["liquid-web-stellarwp/givewp"]}}' \
  "https://api.cyberdatafeed.com/v1/webhooks"
```

- `url` must use **HTTPS** and a public domain name. Redirects are not followed.
- `filters` types: `product` and `source` are JSON arrays of strings, `exploited_only` and `ransomware_only` are booleans, `epss_min` is a number (`0`–`1`), `min_tier` and `layer` are strings. Omit `filters` to receive every change.
- **Save `id`, `secret` (shown once), and `last_seq` immediately.** Initialize your own persisted processed-sequence cursor to this initial `last_seq`.

## Verify and accept a delivery

Each delivery is an HTTP `POST` whose JSON body is one change object (identical to an item in `/v1/changes`'s `changes[]`). Headers follow the **Standard Webhooks** specification:

| Header | Value |
| --- | --- |
| `webhook-id` | The change `id` (unchanged across retries). |
| `webhook-timestamp` | Delivery attempt timestamp in Unix seconds. |
| `webhook-signature` | Space-separated signature(s), each `v1,<base64 HMAC-SHA256>`. |

**Always verify against the exact raw request bytes BEFORE parsing JSON.** Re-serializing parsed JSON breaks the HMAC.

```python
import base64
import hashlib
import hmac
import time


def verify(secret: str, headers: dict[str, str], body: bytes) -> bool:
    """Verify a CyberDataFeed Standard Webhooks delivery against raw request bytes."""
    sent = headers["webhook-timestamp"]
    if abs(time.time() - int(sent)) > 300:
        return False
    key = base64.b64decode(secret.removeprefix("whsec_"))
    message = f"{headers['webhook-id']}.{sent}.".encode() + body
    expected = "v1," + base64.b64encode(hmac.new(key, message, hashlib.sha256).digest()).decode()
    return any(hmac.compare_digest(expected, value) for value in headers["webhook-signature"].split())
```

Delivery handling rules:

- Return any **2xx** status within **10 seconds**, then process asynchronously.
- Deduplicate by `webhook-id` — the same change can be delivered more than once, and changes can arrive out of order.
- Do not rely on HTTP redirects; they are not followed.

## Recover missed changes from a paused webhook

After a failed delivery, CyberDataFeed retries with growing delays starting at 1 minute for **24 hours**, then sets `status` to `paused` and stops delivering. Downgrading to a smaller plan also pauses your newest webhooks above the plan's limit. Check `last_error` on `GET /v1/webhooks` for the cause.

Recovery steps:

1. **Use your own persisted `seq`**, not `GET /v1/webhooks`'s `last_seq`. `GET /v1/webhooks` advances `last_seq` before a change is sent, even when sending it fails, so resuming from it silently skips failed events. Start your own `seq` tracker at the `last_seq` returned by `POST /v1/webhooks` at creation time, and advance it only as you process changes contiguously.
2. Delete the paused webhook (`DELETE /v1/webhooks/{id}`) and create a new one (`POST /v1/webhooks`) with the same filters (save its new `id`, `secret`, and initial `last_seq`).
3. Backfill missed changes by polling `GET /v1/changes?after=<your_seq>` with the exact same filters until `has_more` is `false`. If `/v1/changes` returns HTTP 503 due to the 3-second query limit, narrow `since`/`until` windows and step forward.
4. Deduplicate overlapping events between the backfill and the new webhook by change `id` (`webhook-id`).
