# Portable cosine after verified resolution

**Experimental contract.** Given the same admitted control fit and ordered pair of keys, every accepted computation has exactly the same binary64 word or the same undefined outcome. Each host can use a different algorithm. This is a new metric, `portable_cosine`. The existing `cosine_similarity` retains its original BLAS evaluation.

## What the contract means

Decode each finite binary32 weight as a signed integer times 2⁻¹⁴⁹. The scale cancels. For integer vectors x and y let d be their dot product and b the product of their squared norms. Return undefined for b = 0. Otherwise round d/√b once to nearest binary64 with ties to even. A zero dot product maps to positive zero. The sign of a nonzero dot determines the sign bit.

The [checker](Cosine.lean) avoids floating-point arithmetic. Write f(u) for the exact magnitude of binary64 code u in units of 2⁻¹⁰⁷⁴. To compare the magnitude against the midpoint of codes u and v, compare these two integers.

```text
4 × d² × 2²¹⁴⁸       b × (f(u) + f(v))²
```

Both magnitudes are nonnegative, so squaring preserves their order. The checker compares the proposed magnitude with its immediate neighbors, including one-sided tests at zero and one.

| Obligation | Lean evidence |
|---|---|
| Magnitude codes increase, including the transition to normal values | [units64_strict](Binary64.lean) |
| Equal-length inputs satisfy d² ≤ b | [bounded](Bounds.lean), [exact_range](Cosine.lean) |
| Two adjacent checks select the closest code among all legal codes with ties to even | [nearest_iff and numerical_iff](Nearest.lean) |
| A result exists and all accepted results agree, including zero norms | [exists_accepted and unique](Rounding.lean), [total, zero_iff and parity](Cosine.lean) |
| Same admitted bank and ordered keys imply equality even across independent witnesses | [certified_parity](BoundCosine.lean) uses the [VIPER checker](https://github.com/pvd232/viper/blob/0fe4dd9900a65b3a29de1b44f787497fcb521ffe/lean/Artifact/Core.lean) |
| For one certified pair, equality with the accepted outcome is equivalent to certification of the next outcome | [reuse_iff](BoundCosine.lean) |
| Exact midpoint, signed zero, norm and endpoint regression tests | [Examples.lean](Examples.lean) |

## Results on the saved fit

The two hosts agreed on every one of the 171 new binary64 words. The SHA-256 of the big-endian words in source pair order is `ba6912ba1fcf1a490d6119cfe4101552271a99cd477b4a4a3853115f0c26b42e`. For programs 13 and 15 the new score is **0.8998083548180013**, word `0x3feccb3ae4138c53`.

| Candidate evaluated against the exact contract | [Apple M1](standalone-mac.json) | [Linux EPYC](standalone-linux.json) |
|---|---:|---:|
| Local NumPy dot and norm | 30 / 171 | 21 / 171 |
| Common multiply and sum reduction | 80 / 171 | 80 / 171 |
| Integer proposal checked by Lean | 171 / 171 | 171 / 171 |

The common reduction produced the same 171 words on both hosts. Of those, 91 differ from single rounding of the exact mathematical cosine. The original metric rounds intermediate operations and satisfies its own local bitwise contract. Recorded execution environments identify those differences.

[Standalone checks](compare.py) include 512 edge verdicts, five malformed inputs, agreement with an independent 180-digit decimal calculation on the fit, and 684 rejected mutations per host. Mutations cover either neighboring word, the wrong sign and a false undefined claim on every saved pair.

## What runs on each request

The [pilot](pilot.py) uses a temporary copy of BAMI and a separate [decimal proposal metric](portable_metric.py). Two VIPER workers still run every occurrence. Their private caches key proposals by immutable ordered weight bytes after axis validation. Each request creates a new owner and two fresh executions, writes evidence, authenticates it on reload and renders an SVG.

The first request additionally authenticates the original matrix, checks the complete ordered assignment and submits all 171 proposals to the compiled [Lean driver](Main.lean). Every later admission checks the original frozen plan and the exact score bytes from both workers against the first accepted set. A synchronized wrong score injected after reload failed at both first certification and reuse.

| Median request time | [Mac](mac.jsonl) | [Linux](linux.jsonl) |
|---|---:|---:|
| First request including numerical admission | 487.68 ms | 605.86 ms |
| Numerical admission within first request | 156.26 ms | 161.02 ms |
| Full warm request | 12.36 ms | 25.82 ms |
| Numerical comparison within warm request | 0.28 ms | 0.46 ms |

Four independent sessions of 32 requests ran per host with default scheduling. Each line contains the first request, warm medians, all steps and the validated words. Each step lists numerical gate time followed by whole request time in milliseconds. Warm times are medians of session medians over steps 2–32. Setup of the plan, generation of owner IDs and shutdown are outside these intervals. All eight sessions retained the same 1,368 bytes through 87,552 worker scores. The [core placement comparisons](../cores/README.md) use the existing metric.

## Trust boundary and next integration

The proof covers the decoded integer representation and acceptance relation. Execution still depends on faithful artifact and word decoding, key binding, metric delivery, checker identity, process isolation and observation encoding. A producer can fail to find a candidate. Verification prevents a failed candidate from becoming an accepted score. This guarantee covers this metric and the specified input domain.

The pilot enforces the extra numerical decision **after VIPER reload and before rendering**. VIPER has already written its normal evidence at this point. The extra decision lives only in the session. Before adopting this as a production policy, authenticate the numerical checker and profile with the plan, require acceptance before publication and reconstruct the certificate on independent reload. A changed plan, source, ordered binding or numerical profile requires fresh admission. Keep fresh execution identity and provenance checks for every request.

## Reproduce

Use [BAMI d2641ae](https://github.com/pvd232/bami/blob/d2641ae8e8465c1a3cb61b873b367467b67db380/README.md#verified-center-comparison) with its locked checker, recovered run and activated Python 3.14.6 environment. Set `VIPER_LEAN` to the absolute path to the [0fe4dd9 Lean sources](https://github.com/pvd232/viper/tree/0fe4dd9900a65b3a29de1b44f787497fcb521ffe/lean) and `PORTABLE` to this directory. Use Lean 4.28.0. From the BAMI source root run `OUT="$(mktemp -d)" bash "$PORTABLE/replay.sh"`. [The script](replay.sh) builds in a temporary directory and replays all eight modules with the Lean kernel. Compare the full `words` strings across sessions and hosts.
