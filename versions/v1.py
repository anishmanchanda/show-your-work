"""First version (git tag `before`): one verdict per call, and it may stop whenever it likes."""
import json
import model

MAX_TURNS = 40
TOOLS = [
    {"name": "list_files", "description": "List the project's files. No arguments."},
    {"name": "read_file", "description": "Read one file. Arguments: path."},
    {"name": "search", "description": "Find lines that contain some text. Arguments: text."},
    {"name": "verdict", "description": "Record one claim. Arguments: claim (the exact words), status (supported, wrong or no_evidence), evidence (file and what it says)."},
    {"name": "done", "description": "Finish, once every number in README.md has a verdict. No arguments."},
]
SYSTEM = ("You check a project's README.md. For each number it claims as a result, find the saved result that backs it up. "
          "Reply with one JSON object only: {\"tool\": name, \"args\": {...}}. Use only these tools, never your own:\n" + json.dumps(TOOLS))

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
    if name == "verdict":
        verdicts.append({k: args[k] for k in ("claim", "status", "evidence")})
        return "recorded"
    raise ValueError(f"no tool called {name}")

def run(root, verdicts):
    history = ["Task: check README.md"]
    for _ in range(MAX_TURNS):
        text = model.ask(SYSTEM, TOOLS, history)
        name, result = "unreadable", ""
        try:
            step = json.loads(text[text.index("{"):text.rindex("}") + 1])
            name, args = step["tool"], step.get("args") or {}
            if name == "done":
                return True
            with model.tool_span(TOOLS, name, args) as put:
                result = use_tool(root, name, args, verdicts)
                put("gen_ai.tool.call.result", result)
        except Exception as e:
            result = f"error: {type(e).__name__}: {e}"
        history += [f"You: {text.strip()}", f"Result: {result}"]
    return False
