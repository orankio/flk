# From 2.0 to 3.0

3.0 is a major version. Kept: `observed`, `read`, `reported`, `inherited`, `derived`, `check`, `wrap`,
`supports=`, the model adapters, the four 2.0 laws and ULB 2 as a regression benchmark.

| Change | Effect | What to do |
|---|---|---|
| Receipts | required once you pass `trust=`, or `isolation="local"` / `"isolated"` | nothing to change if you do not use them |
| new schema | 2.0 files are not opened in place | `flk migrate old.db new.db` |
| random identifiers | ids are no longer `m1`, `m2` | keep the returned record |
| claims supported per event | facts from two events no longer combine | state the event when writing |

`migrate` never modifies the old file. It checks the old hash chain first and imports old `observed` records as
unverified. `--trust-legacy` accepts them, and every report then says so.

One gap test, `two_writers`, hooks a 2.0 internal method. Stage 4 replaces it with a test that runs two real
writers at once.
