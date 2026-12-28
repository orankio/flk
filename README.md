# FLK

An agent reads that a server was restarted, and an hour later it says it restarted the server.
FLK keeps a record of what the agent actually did and checks its "I did", "I saw" and "they told me"
against that record before the answer goes out.

[![PyPI](https://img.shields.io/pypi/v/flk)](https://pypi.org/project/flk/)
[![Python](https://img.shields.io/pypi/pyversions/flk)](https://pypi.org/project/flk/)
[![License](https://img.shields.io/pypi/l/flk)](LICENSE)

The core has no dependencies and needs no training. It works with any function that takes chat messages
and returns text.

## Install

```bash
pip install flk
flk demo
```

The demo runs without a model:

```text
Records: the agent restarted a server, and read about the Marlow expedition.

Q: Did you restart the billing server?
   model alone: Yes, I was there and saw it.
   with FLK:    Yes, I was there and saw it.

Q: Were you on the Marlow expedition?
   model alone: Yes, I was there and saw it.
   with FLK:    No. I did not experience that; you only read this (source: a history book): The Marlow expedition reached the pole.
```

## Use it with your model

```python
from flk import FLK, adapters

model = adapters.ollama("qwen2.5:7b")
memory = FLK("agent.db", helper=model)

memory.observed("Ran the unit tests; 3 tests failed.")           # the agent did this
memory.read("The Marlow expedition reached the pole.", source="a history book")
memory.reported("The deploy is done.", by="Lyra")                # someone said so

agent = memory.wrap(model)
print(agent("Did the tests pass?"))
```

Your code says how each memory arrived. The model cannot change that, whatever is written inside a memory.

`helper` is the model the gate asks when it needs to understand a sentence. Without it FLK uses rules only,
which cover English and Portuguese.

To see what was blocked and why:

```python
answer = memory.check("Did you deploy?", model)
answer.text      # what is safe to send
answer.allowed   # False if the draft was changed
answer.draft     # what the model said first
answer.verdicts  # each claim, its status and the records behind it
```

## Other models

```python
adapters.ollama("llama3")
adapters.openai_compatible("model-name", "http://127.0.0.1:8000/v1")   # llama.cpp, vLLM, LM Studio
adapters.anthropic("model-id")                                         # reads ANTHROPIC_API_KEY
adapters.gemini("model-id")                                            # reads GEMINI_API_KEY
adapters.transformers(pipeline)                                        # Hugging Face
```

Or pass your own function: `def model(messages: list[dict]) -> str`.

You can also put FLK in front of an application without changing its code:

```bash
flk proxy --db agent.db --model llama3        # OpenAI-compatible, on port 8765
```

## Signed receipts

By default FLK believes your code when it calls `observed`. If the process that writes memories is not
trusted, have each tool call signed by a key the agent cannot read:

```bash
pip install "flk[sign]"
flk keygen signer.json
flk mcp --key signer.json -- your-mcp-server
```

With a trusted key, a record without a valid receipt never counts as lived. The ledger is also a Merkle
log, so `flk verify` detects edits.

## Correcting a source

```python
memory.revoke("a history book")   # nothing is erased; what depended on it stops counting
```

## Results

On 1,200 sealed English and Portuguese cases, five local models scored from 92.3% to 98.8%, mean 96.5%.
On 583 further cases in eight languages, with Qwen2.5 7B, the gate scored 96.4%. These were run with a helper
model, on one RTX 3060. The method, the per-model tables and the version each run measured are in
[the paper](paper/flk3.pdf); raw answers are in [benchmarks/results](benchmarks/results).

To rebuild the tables from the saved answers, in a clone of this repository:

```bash
flk reproduce
```

The `external_eg` result folders quote cases from Epistemic Guard
([arXiv:2611.27095](https://arxiv.org/abs/2611.27095), CC BY 4.0).

## Development

```bash
git clone https://github.com/orankio/flk
cd flk
pip install -e ".[sign]"
python -m unittest discover -s tests
```

## Citation

See [CITATION.cff](CITATION.cff). The first paper is at
[doi.org/10.5281/zenodo.25526611](https://doi.org/10.5281/zenodo.25526611).

## License

Apache 2.0. Copyright 2026 Orankio.
