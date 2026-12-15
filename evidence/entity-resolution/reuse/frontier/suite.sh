set -eu
cd "$HOMEBASE"
export OUT="$HOMEBASE/compare" PYTHONPATH="$VIPER/src:$BAMIROOT/src" CANDIDATE="$HOMEBASE/shard/.lake/build/bin/probe"
mkdir -p "$OUT"
for label in installed sharded sharded installed sharded installed installed sharded;do
 if [ "$label" = installed ];then
  python "$HOMEBASE/breadth.py" portable_cosine
 else
  python "$HOMEBASE/variant.py"
 fi
done > "$HOMEBASE/$host-compare.jsonl"
wc -l "$HOMEBASE/$host-compare.jsonl"
python "$HOMEBASE/dot.py" > "$HOMEBASE/$host-score.jsonl"
wc -l "$HOMEBASE/$host-score.jsonl"
PYTHONPATH="$VIPER/src:$BAMIROOT/src:$VIPER" python "$HOMEBASE/attack.py" > "$HOMEBASE/$host-attack.txt"
tail -1 "$HOMEBASE/$host-attack.txt"
