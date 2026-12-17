# BAMI supplementary CPU replay

This Mac check used BAMI base 4f78889af5d0dacd35a8c4cef5dd5446565e8be8 and the local VIPER candidate 67e032439f93c6b0bb145268af7463e288f5fcf2. It preserves the existing package lock, scientific receipt and paper tables. The [diagnostic](../../../src/bami/diagnostics/column_replay.py) requires the new private VIPER module. It reads the original fit, producer inventory, trusted checker and retained CPU comparison.

The parent reopened the original receipt. Two processes with distinct owners and executions recovered the panel, reconstructed the graph and checked each selected product. The 4,639 unique dot products supplied four exact input columns. The new compiler evaluated the matched score, swapped score and gap, and checked all seven output fields independently at binary64 precision. Each worker regenerated the complete ordered oracle digest. The parent checked the ordering and counts against the previously verified rows.

The [summary](summary.json) records agreement on all 13,846 field values and binary64 words. Of 1,978 comparisons, the original assignment won 1,937 and the swap won 41. There were zero ties. Every NumPy control returned those same signs. Relative to the stable exact order, FP32 changed 12 positions with row-major storage and 16 with column-major storage. Both counts held when computing the means in FP64 before converting to FP32. The FP64 control preserved the ordering. These observations describe this pinned fit and host. The reversal count was insensitive to the tested floating-point choices.

The [tests](../../../tests/programs/test_column_replay.py) include equal rounded values separated by a nonzero rational gap, reordered ties, worker identity substitutions and reference changes. The [verification log](checks.log) covers these and the related comparison and report tests. I ran the following commands with the VIPER environment activated. The environment variables point to the two candidate checkouts, original inputs and retained records.

```sh
export PYTHONPATH="$V/src:$BB/src"
export BAMI_PORTABLE_INPUTS="$DATA" BAMI_PORTABLE_RECORDS="$REC"
export BAMI_PORTABLE_RECEIPT=0d71b8eae0b9cb997ea859af6e20dad8eaa6838e99c645d867f5c31c676ef339
files=(src/bami/diagnostics/column_replay.py tests/programs/test_column_replay.py)
ruff check "${files[@]}"
ruff format --check "${files[@]}"
env -u PYTHONPATH pyrefly check --search-path "$V/src" --search-path src "${files[@]}"
python -m pytest -q -rs tests/programs/test_{column_replay,portable_comparison,portable_report}.py
python -m bami.diagnostics.column_replay "$DATA" "$REC" "$CHECKER" "$PROBE" --receipt "$BAMI_PORTABLE_RECEIPT"
```
