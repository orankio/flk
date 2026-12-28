"""Where a memory can come from."""
ORIGINS = ("unknown", "inherited", "read", "observed", "inferred", "reported", "generated", "configuration")

# Only what the agent observed itself (including the results of its own actions) is lived.
# Reading lives the act of reading, not the event described. Inferring lives nothing.
FIRSTHAND = frozenset({"observed"})
POSTURES = ("asserted", "hypothetical", "imagined")
