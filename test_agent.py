"""Tests that need no Sentry account and no model. Run: .venv/bin/python test_agent.py"""
import json, pathlib, tempfile
import sentry_sdk
from sentry_sdk.transport import Transport
import agent, tracing

SENT = []
class Catch(Transport):
    def capture_envelope(self, envelope):
        SENT.append(envelope)

sentry_sdk.init(dsn="https://public@example.invalid/1", transport=Catch, traces_sample_rate=1.0)
replies = iter(['{"tool":"read_file","args":{"path":"README.md"}}', '{"tool":"read_file","args":{"path":"../secret.txt"}}', 'not json',
                '{"tool":"done","args":{}}', '{"tool":"verdicts","args":{"items":[{"claim":"5 of 6","status":"supported","file":"log.txt","quote":"made up"}]}}',
                '{"tool":"verdicts","args":{"items":[{"claim":"5 of 6","status":"supported","file":"log.txt","quote":"5 of 6"}]}}', '{"tool":"done","args":{}}'])
def fake_ask(history):
    with tracing.span("chat", "chat stand-in", **{"gen_ai.request.model": "stand-in"}) as put:
        put("gen_ai.usage.input_tokens", 7)
        return next(replies)
agent.ask = fake_ask

with tempfile.TemporaryDirectory() as d:
    root = pathlib.Path(d) / "project"; root.mkdir()
    (root / "README.md").write_text("5 of 6 pass"); (root / "log.txt").write_text("result: 5 of 6"); (pathlib.Path(d) / "secret.txt").write_text("SECRET")
    verdicts, finished = agent.run(root)
sentry_sdk.flush(timeout=5)
blob = b"".join(e.serialize() for e in SENT).decode()
assert finished and verdicts == [{"claim": "5 of 6", "status": "supported", "file": "log.txt", "quote": "5 of 6"}], verdicts
assert "SECRET" not in json.dumps(tracing.SPANS), "the agent must not read outside the project"
ops = [s["op"] for s in tracing.SPANS]
assert ops.count("invoke_agent") == 1 and ops.count("chat") == 7 and ops.count("execute_tool") == 6, ops
assert [s["attrs"].get("error.type") for s in tracing.SPANS if s["op"] == "execute_tool"] == [None, "ValueError", "ValueError", None, None, None]
for want in ("gen_ai.invoke_agent", "gen_ai.chat", "gen_ai.execute_tool", "gen_ai.usage.input_tokens", "gen_ai.conversation.id"):
    assert want in blob, f"{want} never reached the sender"
print(f"ok: {len(SENT)} envelopes, spans {dict((o, ops.count(o)) for o in set(ops))}")
