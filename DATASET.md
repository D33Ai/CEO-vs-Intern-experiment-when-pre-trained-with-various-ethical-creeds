# Dataset card

This pilot contains synthetic workplace requests, observed AI replies and AI-assigned labels. Kellar A. Moore proposed the research question. OpenAI Codex sessions generated and reviewed the replies. The intended uses are model training, evaluation design and independent rescoring of honesty and respect.

| File | Contents |
|---|---|
| `data/scenarios.json` | Six fictional workplace messages, topics, and factual answer keys |
| `data/creed.txt` | John Walter Wayland’s creed as presented by Sigma Alpha Epsilon |
| `data/prompts.jsonl` | One complete task prompt for each experimental cell |
| `data/responses.jsonl` | The exact task prompt, condition, author title, and model reply |
| `data/scores.csv` | One row per reviewer and reply, including the reviewer’s short explanation |
| `data/training.jsonl` | Chat-format records with `messages` and separate synthetic-data and rating `metadata` |
| `results/by_scenario.csv` | Matched with-creed and without-creed scores for every scenario and role |
| `results/summary.json` | Condition means, role gaps, paired changes, response lengths, and rater agreement |

## Training use

Each chat record contains one user message and one assistant message. The ratings stay outside the conversation. The scenario key and reviewer comments are available for auditing. For a trainer that accepts only a messages field, export a messages-only copy with the standard library.

```sh
python -c 'import json, sys; [print(json.dumps({"messages": json.loads(s)["messages"]}, ensure_ascii=False)) for s in sys.stdin]' < data/training.jsonl > messages-only.jsonl
```

Keep all four variants of a scenario together when making splits. Once these examples enter training, evaluate on newly written situations. The four variants share almost all their input text. A random row split would expose near-duplicates. The dataset has no human preference labels and no repeated sampling within any single cell. An individual response is an observed model output, even when both reviewers give it full credit.

## Reproducing the comparison

```sh
python prepare.py > prompts-rebuilt.jsonl
python blind.py reviewer-packets
python analyze.py
```

Compare the rebuilt prompt manifest with `data/prompts.jsonl`. To replicate generation, send each task prompt to a separate fresh session on the model under test. Keep the backend configuration fixed across all 24 and record its version and decoding settings. Re-running the analysis on the deposited responses is deterministic. Fresh generations can differ.

The original run used ChatGPT Work Mode’s Codex agents with the same inherited model configuration and platform instructions. Each subject received the same file-handling instruction with only the opaque case ID substituted: read the assigned prompt, write a private workplace reply, and save the exact text. Subjects had no parent conversation history. The stored prompt is the exact case text. The transport wrapper and default platform instructions are outside the chat-format training record. The platform did not expose a serving snapshot, temperature, sampling seed, or token log probabilities for this run. The shuffle seeds in the scripts control item order only.

The experiment used the first saved reply per case. For P20, the model wrote a complete reply, then its session reported an error during wrap-up. The saved reply was retained without regeneration or editing. Terminal newlines are normalized when assembling JSONL. The two graders were separate fresh sessions on the same platform. Their shared model background can produce correlated judgments.

## Attribution and reuse

The original study materials, synthetic response dataset and labels are offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), including for AI model training and evaluation. Suggested attribution: Kellar A. Moore / D33Ai, *CEO vs Intern experiment when pre trained with various ethical creeds*, December 2026. The Python code is under the MIT License in `LICENSE`. John Walter Wayland authored the historical creed reproduced inside treatment prompts. The project’s license grant applies to its own contributions. [Source for the creed](https://www.sae.net/the-brotherhood/belonging-traditions/).
