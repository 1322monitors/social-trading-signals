# social-trading-signals

[![License: MIT](https://img.shields.io/github/license/1322monitors/social-trading-signals?style=flat-square&color=blue)](LICENSE) [![Last commit](https://img.shields.io/github/last-commit/1322monitors/social-trading-signals?style=flat-square)](https://github.com/1322monitors/social-trading-signals/commits) [![CI](https://github.com/1322monitors/social-trading-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/1322monitors/social-trading-signals/actions/workflows/ci.yml) [![Built for 1322.io](https://img.shields.io/badge/built%20for-1322.io-3b82f6?style=flat-square)](https://1322.io) [![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square)](https://github.com/1322monitors/social-trading-signals/pulls)

Pipe real-time social posts into your trading bot: a small Python harness that opens one 1322 WebSocket per source you trade (X (Twitter), Truth Social and Binance Square), runs them side by side with `asyncio.gather`, and hands each post to your strategy function as it lands. Each source has its own WebSocket feed and key, managed in one dashboard. Delivery, clocked to arrival on each WebSocket: X 150-250ms from publication on X, measured daily (selected X Ultimate accounts ~100ms average, measured); Truth Social regular lanes 150-250ms, with the @realDonaldTrump and @WhiteHouse priority lanes ~50ms average from the moment a post goes public; Binance Square sub-second from the moment a post goes public. Binance Square posts carry their coin pairs and a bullish/bearish tendency when the post has them. Maintained by the 1322 team.

Your bot is only as fast as its slowest input. A persistent WebSocket pushes each post to you as it lands, so a signal-driven strategy reacts in the time it takes to deliver, not on a timer.

- Social alerts for trading bots: https://1322.io/use-cases/trading-bot-social-alerts
- The real-time API: https://1322.io/monitoring-api
- API reference: https://1322.io/docs

## Run

```bash
pip install -r requirements.txt   # websockets>=13, Python 3.9+
X_API_KEY=your-x-api-key \
TRUTH_WS_PATH=your-truth-ws-path TRUTH_WS_KEY=your-truth-ws-key \
BINANCE_WS_PATH=your-binance-ws-path BINANCE_WS_KEY=your-binance-ws-key \
python main.py
```

Set only the sources you trade: a source without its env vars is skipped.

| Source | WebSocket | Env vars | Key |
|---|---|---|---|
| X (Twitter) | `wss://ws.normal.1322.io/ws/normal` | `X_API_KEY` | `X-API-Key` header |
| X Ultimate (optional) | `wss://ws.ultimate.1322.io/ws/ultimate` | `X_ULTIMATE_API_KEY` | the ultimate key, `X-API-Key` header |
| Truth Social | `wss://truth.1322.io/{ws_path}?key={ws_key}` | `TRUTH_WS_PATH`, `TRUTH_WS_KEY` | WS key in the query |
| Binance Square | `wss://binance.1322.io/{ws_path}?key={ws_key}` | `BINANCE_WS_PATH`, `BINANCE_WS_KEY` | WS key in the query |

The X keys are on the API access page in your dashboard. For Truth Social and Binance Square, Copy URL on the Workspace page gives the complete WebSocket URL, with `ws_path` and the WS key in it; the API key is refused on those two sockets. Binance Square also returns both from `GET https://binance.1322.io/v1/ws/status`. Run the bot on your server: your keys are private, and the APIs are not built for browser (CORS) requests.

Output for the documented example frames:

```
connected: x
connected: truth
connected: binance
[x] @exampledesk [-] Q3 numbers are live on the blog.
[truth] @examplecampaign [-] Town hall moves to Thursday at 7pm.
[binance] @examplecrypto [BTCUSDT] Watching #bitcoin hold the weekly level.
```

Each connection reconnects on its own with exponential backoff (1 s, 2 s, 4 s ... capped at 30 s). Events are not queued while a connection is down.

## What `on_signal()` receives

Each source sends its own documented frame. `main.py` reads the fields below and hands `on_signal()` one small dict:

```python
{"platform": "binance", "id": "356349125025001", "handle": "examplecrypto",
 "text": "Watching #bitcoin hold the weekly level.", "coin_pairs": ["BTCUSDT"],
 "tendency": "bullish", "timestamp": "2026-10-15T14:03:20Z"}
```

| Field | X | Truth Social | Binance Square |
|---|---|---|---|
| frames used | `type` is `tweet.mini.update` or `tweet.update` | every message is one post | `type` is `binance.post` |
| `id` | `tweet.id` | `key` | `data.id` |
| `handle` | `tweet.author.handle` | `username` | `data.username` |
| `text` | `tweet.body.text` | `text` | `data.text` |
| `coin_pairs` | `[]` | `[]` | `data.coin_pairs` |
| `tendency` | `""` | `""` | `data.tendency` (`bullish`, `bearish` or empty) |
| `timestamp` | `tweet.created_at` (Unix ms, converted to ISO 8601) | `timestamp` | `data.published_at` |

`main.py` acts once per post: an X tweet arrives in stages that share one `tweet.id`, and on X Ultimate both streams can carry the same tweet.

<details>
<summary>The documented example frames</summary>

X, `tweet.mini.update` ([docs](https://1322.io/docs/x)):

```json
{
  "id": "6f1d2c3b-1322-4a5e-9b7c-0d1e2f3a4b5c",
  "type": "tweet.mini.update",
  "source": "1322",
  "tweet": {
    "id": "1978456123456789012",
    "type": "TWEET",
    "created_at": 1792073001000,
    "author": {
      "id": "1500000000000000001",
      "handle": "exampledesk",
      "name": "Example Desk",
      "verified": false,
      "metrics": {
        "following": 210,
        "followers": 48210
      }
    },
    "subtweet": null,
    "reply": null,
    "quoted": null,
    "body": {
      "text": "Q3 numbers are live on the blog.",
      "urls": [],
      "mentions": []
    },
    "media": {
      "images": [],
      "videos": [],
      "thumbnails": []
    }
  }
}
```

Truth Social post ([docs](https://1322.io/docs/truth)):

```json
{
  "platform": "truth",
  "username": "examplecampaign",
  "display_name": "Example Campaign",
  "user_avatar": "https://example.com/avatar.jpg",
  "user_following": 48,
  "user_followers": 125400,
  "user_id": "109000000000000001",
  "key": "115000000000000001",
  "timestamp": "2026-10-15T14:03:21Z",
  "seen_at": "2026-10-15T14:03:21Z",
  "text": "Town hall moves to Thursday at 7pm.",
  "media": [
    {
      "kind": "image",
      "url": "https://example.com/media/townhall.jpg",
      "poster_url": "",
      "created_at": "2026-10-15T14:03:21Z",
      "source": "own"
    }
  ]
}
```

Binance Square, `binance.post` ([docs](https://1322.io/docs/binance)):

```json
{
  "type": "binance.post",
  "data": {
    "id": "356349125025001",
    "username": "examplecrypto",
    "display_name": "Example Crypto",
    "content_type": "post",
    "is_reply": false,
    "text": "Watching #bitcoin hold the weekly level.",
    "tendency": "bullish",
    "coin_pairs": [
      "BTCUSDT"
    ],
    "hashtags": [
      "bitcoin"
    ],
    "like_count": 12,
    "view_count": 940,
    "published_at": "2026-10-15T14:03:20Z",
    "detected_at": "2026-10-15T14:03:21Z"
  }
}
```

</details>

Replace the `on_signal()` body with your strategy: match tickers or contract addresses, route by author, fan out to several strategies, or place an order. To add another source, write a `from_<source>()` reader for its documented frame and add it to `sources()`; every source's frame is in the [API reference](https://1322.io/docs).

## Plans

X starts at $250/month for 100 accounts, WebSocket included. Truth Social starts at $300/month, with WebSocket +$150/month. Binance Square starts at $300/month, with WebSocket +$100/month. Each additional platform bought in the same checkout is $50/month off. Every plan: https://1322.io/pricing

The official routes, for contrast:

- X: the Activity API bills per event delivered, so its cost follows how often the tracked accounts post (prices: https://1322.io/blog/twitter-api-pricing). X Starter on 1322 is a flat $250/month for 100 accounts, WebSocket included.
- Truth Social: no Truth API contract is needed. Trump Media's interim CEO said Truth API contracts generally run $60,000-$100,000 a month (CBS News); 1322 tracks any public Truth Social account from $300 a month.
- Binance Square: the Square OpenAPI is publish-only (your own creator account, up to 100 posts and 400 uploads a day) and does not read, list or search posts; 1322 streams any tracked creator from $300 a month.

A one-day evaluation is available on request, reviewed by the team, no card: https://1322.io/trial

## Related

- Prediction-market signal router: https://github.com/1322monitors/prediction-market-router
- KOL tweet alert bot: https://github.com/1322monitors/kol-tweet-alert-bot
- Async Python client for the 1322 API: https://github.com/1322monitors/1322-python
- Binance Square: https://github.com/1322monitors/binance-square-realtime
- One consumer per source, all eight sources: https://github.com/1322monitors/social-monitor-examples

MIT licensed.
