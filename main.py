"""Pipe real-time social posts into a trading strategy.

Each source has its own 1322 WebSocket feed and key. This opens one connection
per source you configure (X, Truth Social, Binance Square), runs them side by
side with asyncio.gather, turns each source's documented frame into one small
signal dict and hands it to on_signal() as it lands. Replace the on_signal()
body with your strategy. See README for env vars.
"""
import asyncio
import json
import os
from datetime import datetime, timezone

from websockets.asyncio.client import connect


def on_signal(signal):
    """Your strategy goes here. Called once per post, as it lands.

    signal = {platform, id, handle, text, coin_pairs, tendency, timestamp}
    Place an order, push to a queue, score a sentiment model, etc.
    """
    pairs = ",".join(signal["coin_pairs"]) or "-"
    text = signal["text"].replace("\n", " ")[:140]
    print(f"[{signal['platform']}] @{signal['handle']} [{pairs}] {text}")


def iso_ms(ms):
    """Unix milliseconds -> ISO 8601 (UTC)."""
    if not isinstance(ms, (int, float)):
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def from_x(frame):
    # tweet.mini.update comes first for every tweet; tweet.update repeats the
    # same tweet.id with more fields. Docs: https://1322.io/docs/x
    if frame.get("type") not in ("tweet.mini.update", "tweet.update"):
        return None
    tweet = frame.get("tweet") or {}
    return {
        "platform": "x",
        "id": tweet.get("id"),
        "handle": (tweet.get("author") or {}).get("handle"),
        "text": (tweet.get("body") or {}).get("text") or "",
        "coin_pairs": [],
        "tendency": "",
        "timestamp": iso_ms(tweet.get("created_at")),
    }


def from_truth(frame):
    # Every Truth Social message is one post; key is the post ID.
    # Docs: https://1322.io/docs/truth
    if frame.get("platform") != "truth":
        return None
    return {
        "platform": "truth",
        "id": frame.get("key"),
        "handle": frame.get("username"),
        "text": frame.get("text") or "",
        "coin_pairs": [],
        "tendency": "",
        "timestamp": frame.get("timestamp"),
    }


def from_binance(frame):
    # Every Binance Square frame is {"type", "data"}. Docs: https://1322.io/docs/binance
    if frame.get("type") != "binance.post":
        return None
    data = frame.get("data") or {}
    return {
        "platform": "binance",
        "id": data.get("id"),
        "handle": data.get("username"),
        "text": data.get("text") or "",
        "coin_pairs": data.get("coin_pairs") or [],
        "tendency": data.get("tendency") or "",  # bullish, bearish or empty
        "timestamp": data.get("published_at"),
    }


_seen = {}


def to_signal(raw, normalize):
    """One raw WebSocket message -> a signal dict, or None (not a post, or seen already)."""
    try:
        frame = json.loads(raw)
    except ValueError:
        return None
    signal = normalize(frame) if isinstance(frame, dict) else None
    if not signal:
        return None
    key = (signal["platform"], signal["id"])  # act once per post
    if signal["id"]:
        if key in _seen:
            return None
        _seen[key] = True
        if len(_seen) > 10000:
            del _seen[next(iter(_seen))]
    return signal


def sources():
    """(name, url, headers, normalize) for every source whose env vars are set."""
    out = []
    if os.environ.get("X_API_KEY"):
        out.append(("x", "wss://ws.normal.1322.io/ws/normal",
                    {"X-API-Key": os.environ["X_API_KEY"]}, from_x))
    if os.environ.get("X_ULTIMATE_API_KEY"):  # X Ultimate: its own stream and key
        out.append(("x-ultimate", "wss://ws.ultimate.1322.io/ws/ultimate",
                    {"X-API-Key": os.environ["X_ULTIMATE_API_KEY"]}, from_x))
    if os.environ.get("TRUTH_WS_PATH") and os.environ.get("TRUTH_WS_KEY"):
        out.append(("truth", "wss://truth.1322.io/" + os.environ["TRUTH_WS_PATH"].strip("/")
                    + "?key=" + os.environ["TRUTH_WS_KEY"], {}, from_truth))
    if os.environ.get("BINANCE_WS_PATH") and os.environ.get("BINANCE_WS_KEY"):
        out.append(("binance", "wss://binance.1322.io/" + os.environ["BINANCE_WS_PATH"].strip("/")
                    + "?key=" + os.environ["BINANCE_WS_KEY"], {}, from_binance))
    return out


async def consume(name, url, headers, normalize):
    backoff = 1
    while True:
        try:
            async with connect(url, additional_headers=headers) as ws:
                print(f"connected: {name}")
                backoff = 1
                async for raw in ws:
                    signal = to_signal(raw, normalize)
                    if signal:
                        on_signal(signal)
        except Exception as exc:  # noqa: BLE001
            print(f"{name} disconnected ({exc}); reconnecting in {backoff}s")
        # Events are not queued while you are disconnected: reconnect promptly.
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 30)


async def main():
    feeds = sources()
    if not feeds:
        raise SystemExit("set the env vars for at least one source (see README)")
    await asyncio.gather(*(consume(*feed) for feed in feeds))


if __name__ == "__main__":
    asyncio.run(main())
