"""Tests that need no Sentry account and no model. Run: .venv/bin/python test_agent.py"""
import getpass, json, os, pathlib, socket, subprocess, tempfile, types
import sentry_sdk
from sentry_sdk.transport import Transport
import agent, model, report, run, tracing

SENT = []
class Catch(Transport):
    def capture_envelope(self, envelope):
        SENT.append(envelope)

real_init = sentry_sdk.init
sentry_sdk.init = lambda **options: real_init(**{**options, "transport": Catch})
os.environ["SENTRY_DSN"] = "https://public@example.invalid/1"

def spans():
    """The spans as they would go to Sentry."""
    sentry_sdk.flush(timeout=5)
    return [s for e in SENT for item in e.items if item.type == "span" for s in json.loads(item.payload.get_bytes())["items"]]

def value(span, key):
    return span["attributes"].get(key, {}).get("value")

def play(version, replies):
    """Run a version with a stand-in for agy. Everything else, the tracing included, is the real code."""
    replies = iter(replies)
    def fake_agy(command, **kw):
        assert command[0] == "agy"
        text = next(replies)
        subprocess.run(["true"])  # a real command, so an extra span shows up if the stdlib integration is ever on
        if text == "BROKEN":
            return types.SimpleNamespace(stdout="", returncode=1)
        return types.SimpleNamespace(returncode=0, stdout=json.dumps({"status": "SUCCESS", "num_turns": 1, "response": text, "usage": {
            "input_tokens": 100, "output_tokens": 20, "thinking_tokens": 5, "cache_read_tokens": 900, "total_tokens": 120}}))
    model.subprocess = types.SimpleNamespace(run=fake_agy, DEVNULL=subprocess.DEVNULL)
    SENT.clear(); tracing.SPANS.clear()
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            root = pathlib.Path("project"); root.mkdir(); pathlib.Path("results").mkdir()
            (root / "README.md").write_text("5 of 6 pass"); (root / "log.txt").write_text("result: 5 of 6"); pathlib.Path("secret.txt").write_text("SECRET")
            finished = run.main(version, "test", "project")
            return finished, json.load(open("results/test.json")), spans(), os.path.realpath(d)
        finally:
            os.chdir(here)

tell = lambda name, **args: json.dumps({"tool": name, "args": args})
judge = lambda quote: tell("verdicts", items=[{"claim": "5 of 6", "status": "supported", "file": "log.txt", "quote": quote}])

# v2 and v3: refuse to read outside, refuse made-up quotes, refuse to finish early
for version in ("v2", "v3"):
    finished, saved, sent, folder = play(version, [tell("read_file", path="README.md"), tell("read_file", path="../secret.txt"), tell("read_file", path="none.txt"), "not json",
                                                   tell("done"), judge("made up"), judge("5 of 6"), tell("done")])
    assert finished and saved["verdicts"] == [{"claim": "5 of 6", "status": "supported", "file": "log.txt", "quote": "5 of 6"}], saved["verdicts"]
    assert "SECRET" not in json.dumps(saved), "the agent must not read outside the project"
    assert folder not in json.dumps(saved) and folder not in json.dumps(sent), "folder names must stay on this machine"
    for private in ("/Users/", "/home/", socket.gethostname(), getpass.getuser()):
        assert private not in json.dumps(sent), "nothing about this machine or its user goes to Sentry"
    ops = [value(s, "gen_ai.operation.name") for s in sent]
    assert len(sent) == 16 and ops.count("invoke_agent") == 1 and ops.count("chat") == 8 and ops.count("execute_tool") == 7, ops
    assert len({value(s, "gen_ai.conversation.id") for s in sent}) == 1 and value(sent[0], "gen_ai.conversation.id"), "one conversation ID on every span"
    for s in sent:
        op = value(s, "gen_ai.operation.name")
        assert value(s, "sentry.op") == f"gen_ai.{op}" and value(s, "gen_ai.agent.name") == "Show Your Work" and value(s, "show_your_work.version") == version
        assert s["name"] == {"invoke_agent": "invoke_agent Show Your Work", "chat": f"chat {model.MODEL}", "execute_tool": f"execute_tool {value(s, 'gen_ai.tool.name')}"}[op], s["name"]
        assert (s["status"] == "error") == bool(value(s, "error.type")), s
        if op == "chat":
            assert value(s, "gen_ai.usage.input_tokens") == 1000 and value(s, "gen_ai.usage.cache_read.input_tokens") == 900, "cached tokens are part of the input"
            assert json.loads(value(s, "gen_ai.input.messages"))[0]["role"] == "user" and value(s, "gen_ai.response.model")
        if op == "execute_tool":
            assert value(s, "gen_ai.tool.description") and value(s, "gen_ai.tool.call.arguments")
    assert sum(s["status"] == "error" for s in sent) == 3, "outside read, missing file and early done"

# v1 still stops whenever it likes
finished, saved, sent, _ = play("v1", [tell("verdict", claim="5 of 6", status="supported", evidence="log.txt"), tell("done")])
assert finished and len(saved["verdicts"]) == 1 and len(sent) == 4

# a failed agy call is saved and sent as an error, with the verdicts so far
finished, saved, sent, _ = play("v3", [judge("5 of 6"), "BROKEN"])
assert not finished and saved["error"].startswith("RuntimeError") and len(saved["verdicts"]) == 1
assert [value(s, "gen_ai.operation.name") for s in sent if s["status"] == "error"] == ["chat", "invoke_agent"]

# a true claim with a 7 in it doesn't count as catching the planted "7 of 21 flip"
assert report.score([{"claim": "BML Munjal ₹8,70,000 dearer", "status": "wrong"}, {"claim": "In 11 of 21", "status": "wrong"}]) == (["₹8,70,000 dearer"], ["In 11 of 21"])
print("ok: 5 checks passed")
