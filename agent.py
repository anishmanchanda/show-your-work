"""Show Your Work: check every number a README claims against the project's own saved results."""
import json, pathlib, re, subprocess, sys, tempfile, uuid
import tracing

MODEL, NAME, MAX_TURNS = "gemini-4-hydrogen-low", "Show Your Work", 40
TOOLS = [
    {"name": "list_files", "description": "List the project's files. No arguments."},
    {"name": "read_file", "description": "Read one file. Arguments: path."},
    {"name": "search", "description": "Find lines that contain some text. Arguments: text."},
    {"name": "verdicts", "description": "Record many claims in one call. Arguments: items, a list of {claim (the exact words from README.md, with the number), status (supported, wrong, no_evidence or not_a_result), file, quote (exact words copied from that file; both empty for no_evidence and not_a_result)}."},
    {"name": "done", "description": "Finish. Refused while a number in README.md has no verdict. No arguments."},
]
SYSTEM = ("You check a project's README.md. For each number it claims as a result, find the saved result that backs it up. "
          "Reply with one JSON object only: {\"tool\": name, \"args\": {...}}. Use only these tools, never your own:\n" + json.dumps(TOOLS))

def ask(history):
    """One model call through the agy command line. Returns its text and token counts."""
    prompt = SYSTEM + "\n\nSo far:\n" + "\n".join(history) + "\n\nNext JSON:"
    with tracing.span("chat", f"chat {MODEL}", **{"gen_ai.request.model": MODEL, "gen_ai.provider.name": "google", "gen_ai.agent.name": NAME,
                      "gen_ai.system_instructions": SYSTEM, "gen_ai.input.messages": json.dumps([{"role": "user", "parts": [{"type": "text", "content": "\n".join(history)}]}])}) as put:
        with tempfile.TemporaryDirectory() as empty:
            run = subprocess.run(["agy", "--output-format", "json", "--sandbox", "--model", MODEL, "--disable-slash-commands", "-p", prompt],
                                 cwd=empty, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
        reply = json.loads(run.stdout[run.stdout.index("{"):])
        if reply["status"] != "SUCCESS":
            raise RuntimeError(reply["status"])
        use = reply["usage"]
        put("gen_ai.response.model", MODEL)
        put("gen_ai.usage.input_tokens", use["input_tokens"] + use["cache_read_tokens"])  # agy leaves cached tokens out; Sentry wants them in
        put("gen_ai.usage.output_tokens", use["output_tokens"])
        put("gen_ai.usage.cache_read.input_tokens", use["cache_read_tokens"])
        put("gen_ai.usage.reasoning.output_tokens", use["thinking_tokens"])
        put("gen_ai.output.messages", json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": reply["response"]}]}]))
        return reply["response"]

NUMBER = re.compile(r"[$₹]?\d[\d,]*(?:\.\d+)?%?")

def numbers(text):
    """Numbers in the prose: not in code, links or list markers."""
    text = re.sub(r"```.*?```|`[^`]*`|\]\([^)]*\)|^\d+\. ", " ", text, flags=re.S | re.M)
    return [n.rstrip(",") for n in NUMBER.findall(text)]

def missing(root, verdicts):
    seen = {n for v in verdicts for n in numbers(v["claim"])}
    return list(dict.fromkeys(n for n in numbers((root / "README.md").read_text()) if n not in seen))

def use_tool(root, name, args, verdicts):
    files = sorted(p for p in root.rglob("*") if p.is_file())
    if name == "list_files":
        return "\n".join(str(p.relative_to(root)) for p in files)
    if name == "read_file":
        path = (root / args["path"]).resolve()
        if root not in path.parents:
            raise ValueError("outside the project")
        return path.read_text()
    if name == "search":
        hits = [f"{p.relative_to(root)}:{i}: {line}" for p in files for i, line in enumerate(p.read_text().splitlines(), 1) if args["text"].lower() in line.lower()]
        return "\n".join(hits) or "no lines found"
    if name == "verdicts":
        problems = []
        for item in args["items"]:
            v = {k: str(item.get(k) or "") for k in ("claim", "status", "file", "quote")}
            source = (root / v["file"]).resolve()
            if v["status"] in ("supported", "wrong") and not (root in source.parents and source.is_file() and v["quote"] and v["quote"] in source.read_text()):
                problems.append(f"not recorded, the quote is not in {v['file']}: {v['claim']}")
                continue
            verdicts.append(v)
        return "\n".join([f"{len(args['items']) - len(problems)} recorded", *problems])
    if name == "done":
        left = missing(root, verdicts)
        if left:
            raise ValueError("no verdict yet for: " + "; ".join(left))
        return "finished"
    raise ValueError(f"no tool called {name}")

def run(root):
    root, history, verdicts, finished = pathlib.Path(root).resolve(), ["Task: check README.md"], [], False
    with tracing.span("invoke_agent", f"invoke_agent {NAME}", **{"gen_ai.agent.name": NAME, "gen_ai.request.model": MODEL, "gen_ai.conversation.id": uuid.uuid4().hex}) as put:
        for _ in range(MAX_TURNS):
            text = ask(history)
            name, result = "unreadable", ""
            try:
                step = json.loads(text[text.index("{"):text.rindex("}") + 1])
                name, args = step["tool"], step.get("args") or {}
                with tracing.span("execute_tool", f"execute_tool {name}", **{"gen_ai.tool.name": name, "gen_ai.agent.name": NAME, "gen_ai.tool.call.arguments": json.dumps(args, ensure_ascii=False)}) as tool:
                    result = use_tool(root, name, args, verdicts)
                    tool("gen_ai.tool.call.result", result[:2000])
                if name == "done":
                    finished = True
                    break
            except Exception as e:
                result = f"error: {type(e).__name__}: {e}"
            history += [f"You: {text.strip()}", f"Result: {result}"]
        put("show_your_work.verdicts", len(verdicts))
        put("show_your_work.finished", finished)
        put("show_your_work.unchecked_numbers", len(missing(root, verdicts)))
    return verdicts, finished

if __name__ == "__main__":
    label = sys.argv[1]
    sent = tracing.start(f"show-your-work@{label}")
    verdicts, finished = run(sys.argv[2] if len(sys.argv) > 2 else "sample")
    tracing.save(f"results/{label}.json", {"sent_to_sentry": sent, "finished": finished, "verdicts": verdicts})
    print(label, "finished" if finished else "stopped early", len(verdicts), "verdicts")
