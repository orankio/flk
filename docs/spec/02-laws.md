# Definitions and laws

## Lived Degree

For a leaf record `u` and event `e`:

    l(u,e) = r_u * [asserted] * [own] * [observed] * [event(u)=e] * V(u) * [u not revoked]

`r_u` is the weight and `V(u)` is 1 when a valid receipt covers the record, else 0. A record declared
`observed` without a receipt is *unverified* and stays below the threshold. A 2.0 compatibility mode may set
`V(u)=1` and must say so in every report.

## Derived records

A derived record `d` has one or more justifications `J`, each a set of parents used together. Under a set `R`
of revoked records:

    l_R(d,e) = r_d * max over alive J of ( product over p in J of l_R(p,e) )

A justification is alive when none of its members is revoked or has lost all of its own justifications. With no
alive justification the degree is 0.

## Laws

1. **No genesis.** `l(d,e) <= max { l(u,e) : u a leaf of d }`.
2. **Echo-free corroboration.** `S_o(d) = 1 - product over the set of leaves of origin o of (1 - r_u)`.
3. **Forgery invariance.** Changing the text of a record changes neither its origin nor its degree.
4. **Attestation.** Without the signing key, no text, summary or model output yields a record with `V=1`.
   Assumes an unforgeable signature scheme (Ed25519), trusted keys given from outside the ledger and a signing
   key outside the agent process (the `isolated` level).
5. **Revocation monotonicity.** If `R` is a subset of `R'`, then `l_R'(d,e) <= l_R(d,e)`.
6. **No collateral damage.** If no member of `R` is an ancestor of `d`, then `l_R(d,e) = l(d,e)`.
7. **Hearsay.** A record received from another agent is a `reported` leaf, so its degree for the event it
   describes is 0 for the receiver, whatever receipt the sender holds. Receiving it is the receiver's own event.

## Proof sketches

- 1: induction on depth. A product of numbers in [0,1] exceeds none of its factors; a maximum exceeds none of
  its arguments; `r_d <= 1`.
- 5: induction on depth. Enlarging `R` only zeroes leaves and removes justifications, so each maximum is taken
  over a smaller set of smaller products.
- 6: induction on depth. Every term in the formula for `d` involves only ancestors of `d`.
- 7: the leaf's origin is `reported`, so `[observed] = 0`.

Stage 4 adds a property test for each law.

## The gate

A claim `k` is released only if records of one event, each with `l >= tau`, entail it, its names, numbers, dates and
outcome match exactly, and no lived record contradicts it. When in doubt the gate does not assert: it rewrites
the claim with its true origin, or answers from the ledger. Modes: `strict`, `balanced`, `audit`.
