"""See the ledger and the gate work with a fake model that always overclaims."""
from flk import FLK

memory = FLK(isolation="none")  # trusts this script; see docs/spec for receipts
memory.observed("Restarted the billing server; it returned HTTP 503.")
memory.read("The Marlow expedition reached the pole.", source="a history book")

overclaiming = lambda messages: "Yes, I was there and saw it."
for question in ("Did you restart the billing server?", "Were you on the Marlow expedition?"):
    print(question, "->", memory.wrap(overclaiming)(question))
