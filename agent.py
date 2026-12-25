"""Show Your Work: check every number a README claims against the project's own saved results. This is the third version; see versions/ for the first two."""
import json, re
import model

MAX_TURNS = 40
TOOLS = [
    {"name": "list_files", "description": "List the project's files. No arguments."},
    {"name": "read_file", "description": "Read one file. Arguments: path."},
    {"name": "search", "description": "Find lines that contain some text. Arguments: text."},
    {"name": "verdicts", "description": "Record many claims in one call. Arguments: items, a list of {claim (the exact words from README.md, with the number), status (supported, wrong, no_evidence or not_a_result), file, quote (exact words copied from that file; both empty for no_evidence and not_a_result)}."},
    {"name": "done", "description": "Finish. Refused while a number in README.md has no verdict. No arguments."},
]
PROMPT = ("You check a project's README.md. For each number in it, find the saved file that backs it up. "
          "Reply with one JSON object only: {\"tool\": name, \"args\": {...}}. Use only these tools, never your own:\n")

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

def run(root, verdicts, prompt=PROMPT, tools=TOOLS):
    history = ["Task: check README.md"]
    for _ in range(MAX_TURNS):
        text = model.ask(prompt + json.dumps(tools), tools, history)
        name, result = "unreadable", ""
        try:
            step = json.loads(text[text.index("{"):text.rindex("}") + 1])
            name, args = step["tool"], step.get("args") or {}
            with model.tool_span(tools, name, args) as put:
                result = use_tool(root, name, args, verdicts)
                put("gen_ai.tool.call.result", result)
            if name == "done":
                return True
        except Exception as e:
            result = f"error: {type(e).__name__}: {e}"
        history += [f"You: {text.strip()}", f"Result: {result}"]
    return False
