"""Summarise saved runs: time, tokens, repeated tool calls, and which planted mistakes were caught."""
import collections, json, sys
import pathlib
from agent import missing
key = json.load(open("answers.json"))
for path in sys.argv[1:]:
    r = json.load(open(path)); chats = [s for s in r["spans"] if s["op"] == "chat"]; tools = [s for s in r["spans"] if s["op"] == "execute_tool"]
    wrong = [v for v in r["verdicts"] if v["status"] == "wrong"]
    caught = [k["wrong"] for k in key if any(k["wrong"] in v["claim"] for v in wrong)]
    calls = collections.Counter((s["name"], s["attrs"]["gen_ai.tool.call.arguments"]) for s in tools)
    print(f"{path}: finished {r['finished']}, {len(chats)} model calls, {sum(s['seconds'] for s in chats):.0f} s, "
          f"{sum(s['attrs'].get('gen_ai.usage.input_tokens', 0) for s in chats):,} input tokens ({sum(s['attrs'].get('gen_ai.usage.cache_read.input_tokens', 0) for s in chats):,} of them cached), {sum(s['attrs'].get('gen_ai.usage.output_tokens', 0) for s in chats):,} output tokens, "
          f"{sum(n - 1 for n in calls.values())} repeated tool calls, {sum('error.type' in s['attrs'] for s in r['spans'])} errors, "
          f"{len(r['verdicts'])} verdicts, numbers never checked: {missing(pathlib.Path("sample"), r["verdicts"])}, caught {len(caught)} of {len(key)} {caught}, other claims called wrong: {[v['claim'] for v in wrong if not any(k['wrong'] in v['claim'] for k in key)]}")
