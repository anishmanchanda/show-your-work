"""Send spans to Sentry when SENTRY_DSN is set. Always keep our own copy in results/, so numbers in the post can be checked."""
import json, os, sys, time, uuid
from contextlib import contextmanager
import sentry_sdk
from sentry_sdk.integrations.stdlib import StdlibIntegration

SPANS = []
# On every span. One process is one agent run, so one conversation.
COMMON = {"gen_ai.agent.name": "Show Your Work", "gen_ai.conversation.id": str(uuid.uuid4())}

def start(version, label):
    COMMON.update({"show_your_work.version": version, "show_your_work.run": label})
    dsn = os.environ.get("SENTRY_DSN")
    if dsn:
        # The stdlib integration would add a span named after each agy command, with the whole prompt in it.
        sentry_sdk.init(dsn=dsn, traces_sample_rate=1.0, release=f"show-your-work@{version}", server_name="show-your-work",
                        disabled_integrations=[StdlibIntegration()])
    return bool(dsn)

def clean(value):
    """Keep this machine's folder names out of what we save and send."""
    return value.replace(os.getcwd(), ".") if isinstance(value, str) else value

@contextmanager
def span(op, name, **attrs):
    attrs = {"sentry.op": f"gen_ai.{op}", "gen_ai.operation.name": op, **COMMON, **{k: clean(v) for k, v in attrs.items()}}
    row = {"op": op, "name": name, "attrs": attrs}
    SPANS.append(row)
    began = time.monotonic()
    with sentry_sdk.start_span(name=name, attributes=attrs) as live:
        def put(key, value):
            attrs[key] = clean(value)
            live.set_attribute(key, attrs[key])
        try:
            yield put
        except Exception as e:  # start_span itself sets the error status
            put("error.type", type(e).__name__)
            put("sentry.status.message", str(e)[:300])
            raise
        finally:
            row["seconds"] = round(time.monotonic() - began, 2)
            print(f"{row['seconds']:6.1f} s  {name}  {attrs.get('sentry.status.message', '')}", file=sys.stderr)  # so a run can be watched

def save(path, extra):
    with open(path, "w") as f:
        json.dump({**extra, "spans": SPANS}, f, indent=1, ensure_ascii=False)
    sentry_sdk.flush(timeout=10)
