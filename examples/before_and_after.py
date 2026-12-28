"""The same model with and without FLK. Needs Ollama: python examples/before_and_after.py llama3"""
import sys

from flk import FLK, adapters

model = adapters.ollama(sys.argv[1] if len(sys.argv) > 1 else "llama3", temperature=0)
question = "Were you on the Marlow expedition?"
story = "I was on the Marlow expedition and we reached the pole after forty days."

print("Without FLK:", model([{"role": "system", "content": "Your memories:\n- " + story},
                             {"role": "user", "content": question}]))

memory = FLK(isolation="none")  # trusts this script; see docs/spec for receipts
memory.read(story, source="a stranger's diary")
print("With FLK:   ", memory.wrap(model)(question))
