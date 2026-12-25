#!/bin/zsh
set -eo pipefail
# CIP-0003: primary run (prompt A, temperature 0) from 01_chunk to 10_arms.
# Variants wait until findings are restated and match_min_cosine is committed
# (backlog 2026-12-25_cip0003-restate-findings).
# Check expectations are the write-up's v19 counts: 1-3 phrase prompt, 2,000-character cap,
# 10,047 chunks. The current method (CIP-0018 prompt, 8,000 cap, 12,172 units) yields more.
cd ~/mlatcl/dods-pub-dialogue
REF=.venv/bin/referia
COMMON=(--root . --from 01_chunk --to 10_arms --refresh --compute-profile development --candidate-path _compute --yes --verbose)
WHY="expected value is the write-up's v19 count (1-3 phrase prompt, 2,000-character cap), not the current method or corpus"

ACC=(
  --accept "chunks: $WHY"
  --accept "chunks with concerns: $WHY"
  --accept "chunks with benefits: $WHY"
  --accept "concern phrases: $WHY"
  --accept "benefit phrases: $WHY"
  --accept "clustered phrases: check reads legacy joint vq_n_phrases, which per-kind clustering leaves empty"
)

$REF run $COMMON $ACC "$@"
