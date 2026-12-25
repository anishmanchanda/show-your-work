"""Second version (git tag `after`): verdicts in batches, quotes checked, and done refused while a number has no verdict."""
import json
import agent

TOOLS = [
    {"name": "list_files", "description": "List the project's files. No arguments."},
    {"name": "read_file", "description": "Read one file. Arguments: path."},
    {"name": "search", "description": "Find lines that contain some text. Arguments: text."},
    {"name": "verdicts", "description": "Record many claims in one call. Arguments: items, a list of {claim (the exact words from README.md, with the number), status (supported, wrong, no_evidence or not_a_result), file, quote (exact words copied from that file; both empty for no_evidence and not_a_result)}."},
    {"name": "done", "description": "Finish. Refused while a number in README.md has no verdict. No arguments."},
]
PROMPT = ("You check a project's README.md. For each number it claims as a result, find the saved result that backs it up. "
          "Reply with one JSON object only: {\"tool\": name, \"args\": {...}}. Use only these tools, never your own:\n")
SYSTEM = PROMPT + json.dumps(TOOLS)

def run(root, verdicts):
    return agent.run(root, verdicts, PROMPT, TOOLS)
