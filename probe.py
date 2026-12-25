"""Which wording made the agent file "91% of colleges" as not_a_result? Replay the moment after-1 decided it, changing one text at a time.
Run: .venv/bin/python probe.py prompt|tool|nothing label"""
import json, pathlib, sys
import model, tracing
from versions import v2

OLD_PROMPT = "For each number it claims as a result, find the saved result that backs it up. "
NEW_PROMPT = "For each number in it, find the saved file that backs it up. "
OLD_TOOL = "both empty for no_evidence and not_a_result)}."
NEW_TOOL = OLD_TOOL + (" Use no_evidence for a statement that could be true or false when you have looked through the saved files and none of them backs it, "
                       "whoever first made the statement. Use not_a_result only when the number states no fact, such as part of a name, a link or an instruction.")

def replay():
    chats = [s for s in json.load(open("results/after-1.json"))["spans"] if s["op"] == "chat"]
    return json.loads(chats[3]["attrs"]["gen_ai.input.messages"])[0]["parts"][0]["content"]  # README and both result files read, nothing judged yet

if __name__ == "__main__":
    change, label = sys.argv[1:]
    tools, system = json.dumps(v2.TOOLS), v2.SYSTEM
    if change == "prompt":
        assert OLD_PROMPT in system
        system = system.replace(OLD_PROMPT, NEW_PROMPT)
    elif change == "tool":
        assert OLD_TOOL in tools
        tools, system = tools.replace(OLD_TOOL, NEW_TOOL), system.replace(OLD_TOOL, NEW_TOOL)
    text = model.ask(system, json.loads(tools), [replay()])
    pathlib.Path(f"results/probes/{label}.json").write_text(json.dumps({"changed": change, "reply": text, "spans": tracing.SPANS}, indent=1, ensure_ascii=False))
    for item in json.loads(text[text.index("{"):text.rindex("}") + 1])["args"].get("items", [{"claim": text, "status": "?"}]):
        print(item["status"], "|", item["claim"][:110], "|", item.get("file"))
