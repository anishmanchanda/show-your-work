"""Send spans to Sentry when SENTRY_DSN is set. Always keep our own copy in results/, so numbers in the post can be checked."""
import json, os, time
from contextlib import contextmanager
import sentry_sdk

SPANS = []

def start(release):
    dsn = os.environ.get("SENTRY_DSN")
    if dsn:
        sentry_sdk.init(dsn=dsn, traces_sample_rate=1.0, release=release)
    return bool(dsn)

@contextmanager
def span(op, name, **attrs):
    attrs = {"sentry.op": f"gen_ai.{op}", "gen_ai.operation.name": op, **{k: v for k, v in attrs.items()}}
    row = {"op": op, "name": name, "start": time.time(), "attrs": attrs}
    SPANS.append(row)
    with sentry_sdk.start_span(name=name, attributes=attrs) as live:
        def put(key, value):
            attrs[key] = value
            live.set_attribute(key, value)
        try:
            yield put
        except Exception as e:
            put("error.type", type(e).__name__)
            raise
        finally:
            row["seconds"] = round(time.time() - row.pop("start"), 2)

def save(path, extra):
    json.dump({**extra, "spans": SPANS}, open(path, "w"), indent=1, ensure_ascii=False)
    sentry_sdk.flush(timeout=10)
