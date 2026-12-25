"""Put four wrong numbers in the sample README. The answer key stays outside the folder the agent can read."""
import json
SWAPS = [("$10,200 cheaper", "$12,200 cheaper"), ("534 of them", "634 of them"), ("4 of 21 flip", "7 of 21 flip"), ("₹7,80,000 dearer", "₹8,70,000 dearer")]
text, key = open("sample/README.md").read(), []
for right, wrong in SWAPS:
    assert text.count(right) == 1, right
    text = text.replace(right, wrong)
    key.append({"wrong": wrong.split(" ")[0], "right": right.split(" ")[0], "phrase": wrong})
open("sample/README.md", "w").write(text)
json.dump(key, open("answers.json", "w"), indent=1, ensure_ascii=False)
