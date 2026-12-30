#!/bin/zsh
set -eo pipefail
# Primary run (prompt A, k = 75, temperature 0) from 01_chunk to 10_arms.
# Variants wait until findings are restated from this run (CIP-0005, step 6).
#
# Two parts. 01_chunk to 02_embed run without --refresh, so only reports and
# units without a current result are processed and existing paid extracts and
# embeddings are reused. 03_cluster onwards depend on the whole corpus, so they
# are refreshed. If the first part stops, nothing after it runs; running the
# script again carries on from what was saved.
#
# ./overnight.zsh --dry-run shows the plan. Before the first part has run, the
# plan does not count units that 01_chunk has still to make.
#
# Check expectations are the write-up's v19 counts: 1-3 phrase prompt, 2,000-character cap,
# 10,047 chunks. The current method (CIP-0018 prompt, 8,000 cap, 73 reports) yields more.
cd ~/mlatcl/dods-pub-dialogue
# caffeinate keeps the Mac awake for as long as each part runs.
REF=(caffeinate -is .venv/bin/referia)
COMMON=(--root . --compute-profile development --candidate-path _compute --yes --verbose)
WHY="expected value is the write-up's v19 count (1-3 phrase prompt, 2,000-character cap), not the current method or corpus"

ACC=(
  --accept "chunks: $WHY"
  --accept "chunks with concerns: $WHY"
  --accept "chunks with benefits: $WHY"
  --accept "concern phrases: $WHY"
  --accept "benefit phrases: $WHY"
)
ACC_CLUSTER=(
  --accept "clustered phrases: check reads legacy joint vq_n_phrases, which per-kind clustering leaves empty"
)

$REF run $COMMON --from 01_chunk --to 02_embed $ACC "$@"
$REF run $COMMON --from 03_cluster --to 10_arms --refresh $ACC_CLUSTER "$@"
