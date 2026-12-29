"""Record one asynchronous panel decision per batch. No input prompts or OCR."""
import argparse
import json
import math
from pathlib import Path
import time


WINDOW = 180


def decide(path, action, at=None):
    """The host records question/answer events. Readers can wait or resume."""
    now = time.time()
    at = now if at is None else at
    if not math.isfinite(at) or not 0 < at <= now:
        raise ValueError("expected a past or current Unix timestamp in seconds")
    if action == "start" and not path.exists():
        with path.open("x", encoding="utf-8") as stream:
            json.dump({"asked": at}, stream)
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or type(state.get("asked")) not in (int, float):
        raise ValueError("invalid panel decision file")
    asked = state["asked"]
    if not 0 < asked <= now or at < asked:
        raise ValueError("invalid panel event order")
    deadline = asked + WINDOW
    if "choice" in state:
        if state["choice"] not in ("whole", "verify") or not asked <= state["answered"] < deadline:
            raise ValueError("invalid panel answer")
        return dict(state, reason="user", remaining=0)
    if action in ("whole", "verify") and at < deadline:
        state.update(choice=action, answered=at)
        # Only the host writes answers. A background waiter never overwrites one.
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("x", encoding="utf-8") as stream:
            json.dump(state, stream)
        tmp.replace(path)
        return dict(state, reason="user", remaining=0)
    if now >= deadline:
        return dict(state, choice="whole", reason="timeout", remaining=0)
    return dict(state, choice="pending", remaining=math.ceil(deadline - now))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path, help="batch-specific decision JSON")
    parser.add_argument("action", choices=("start", "whole", "verify", "status", "wait"))
    parser.add_argument("--at", type=float, help="host event time (Unix seconds)")
    args = parser.parse_args()
    try:
        result = decide(args.state, args.action, args.at)
        while args.action == "wait" and result["choice"] == "pending":
            time.sleep(max(0, min(0.5, result["asked"] + WINDOW - time.time())))
            result = decide(args.state, "status")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
