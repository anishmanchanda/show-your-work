# Show Your Work

An agent that reads a project's README, takes each number in it, and looks for the saved file that backs it up. For each claim it answers supported, wrong, no evidence, or not a result, and it has to quote the file. Every run is traced with Sentry Agent Tracing.

It's for people who publish results and want to catch a wrong number before a reader does.

## Try it
You need Python 3, and the `agy` command line signed in to your own account. The tests need neither `agy` nor Sentry.
```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python test_agent.py
.venv/bin/python run.py v3 my-run      # about 2 minutes, writes results/my-run.json
.venv/bin/python report.py results/my-run.json
```

## The three versions
| Version | File | What it does |
|---|---|---|
| v1 | `versions/v1.py` | Records one verdict per call and may stop whenever it likes |
| v2 | `versions/v2.py` | Records verdicts in batches, checks that each quote really is in the file, and can't finish while a number has no verdict |
| v3 | `agent.py` | The same as v2, but the prompt asks about every number, not only numbers "claimed as a result" |

v1 and v2 use the same prompts, tools and rules as the git tags `before` and `after`. Only the tracing, the token count and the saving of failed runs changed. All three share `model.py` and `tracing.py`.

## What gets traced
- One `invoke_agent` span for the run, one `chat` span for each `agy` call and one `execute_tool` span for each tool the agent uses.
- Each span has the same conversation ID, the version and the run name.
- `chat` spans have the messages, the tool list and the tokens. `agy` leaves cached tokens out of its `input_tokens`, so we add them back, because Sentry counts them as part of the input. What `agy` really said is kept in `agy.usage`.
- Failed tools have an error status, the error type and the message.

Every run also saves the same spans in `results/`, so the numbers can be checked without a Sentry account.

## Send the traces to Sentry
Type this, paste your project's DSN and press Return. The DSN doesn't show on screen and doesn't get saved in a file.
```
read -rs SENTRY_DSN && export SENTRY_DSN
./send.sh
```
`send.sh` runs all three versions live, one after the other, and refuses to start without the variable. It never replays saved runs. `./send.sh v3` runs only one version.

## Results
| | v1 (5 runs) | v2 (4 runs) | v3 (3 runs) |
|---|---|---|---|
| Time, runs that went alone | 109, 110 and 125 s | 114 and 130 s | 134, 142 and 160 s |
| `agy` calls | 7 to 13 | 7 to 8 | 9 every time |
| Input tokens, cached ones included | 140,972 to 270,205 | 164,635 to 188,980 | 192,907 to 193,402 |
| Cached part of the input | 17,280 to 107,010 | 86,491 to 125,762 | 88,671 to 138,543 |
| Output tokens | 3,070 to 5,938 | 3,018 to 4,532 | 3,810 to 4,056 |
| Numbers with no verdict | 5 to 7 | 0 | 0 |
| Planted mistakes caught, out of 4 | 4 every time | 4 every time | 4 every time |
| True claims called wrong | 0 | 0 | 0 |
| True numbers inside a claim called wrong | 5 to 12 | 1 to 5 | 1 every time |
| "91% of colleges" filed as | skipped every time | not a result every time | no evidence every time |

Eight of these runs went one at a time, with nothing else calling `agy`: six local ones (`results/clean*`), two for each version, and two sent live to Sentry (`results/sentry-*`), one of v1 and one of v3. The other four (`before-*` and `after-*`) came earlier. Some of those ran at the same time, so we leave out their timings, but their tokens and verdicts count. We stopped there because the `agy` allowance was nearly used up.

**What got better:** v2 and v3 give every number a verdict, and v3 also files the 91% claim correctly.
**What didn't:** all three versions caught all four planted mistakes, so the changes didn't improve that. In the runs that went alone v3 was slower than v1. There's no token saving to claim: v1's runs differ so much from each other that their range covers v2 and v3.

### How much of the input is `agy` itself
We sent `agy` one tiny prompt, "Reply with the word ok.", three times. Each one used 18,195 input tokens (`results/overhead.json`). Our words are only a few of those. `agy` adds the rest to every call, and we can't see or remove it. Counted once per call, it was 67% to 90% of all input tokens in the eight runs that went alone.

## Limits
- We tested one README, and we changed the agent while looking at it. We don't know how well it does on others.
- "Unchecked numbers" compares the numbers themselves, not each place they appear. If one 7 has a verdict, another 7 counts as checked.
- v2 and v3 can't finish with unchecked numbers, so their zero comes from that rule, not from a cleverer model.
- The quote check shows that the words are in the file. It doesn't show that they prove the claim.
- We can't quote a cost. `agy` doesn't report one, and we have no price for the model name it uses.

See [DISCLOSURES.md](DISCLOSURES.md) for what Claude wrote, which mistakes we planted and which runs overlapped.
