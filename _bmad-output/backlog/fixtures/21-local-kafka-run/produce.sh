#!/usr/bin/env bash
# Setup and test records for pipeline.local.yaml (local broker, no SASL). Run from this folder.
# Only fx21- topics and the fx21-group group are created; "produce.sh cleanup" removes exactly those.
set -euo pipefail
case "${1:-}" in
  setup)
    rpk topic create fx21-events -p 3
    rpk topic create fx21-dedup-keys -p 3 \
      -c cleanup.policy=compact,delete -c retention.ms=86400000 -c segment.ms=600000 ;;
  run1)   # K-1, K-2, a K-1 duplicate, a keyless record
    printf 'K-1 a\nK-2 c\nK-1 a-dup\n' | rpk topic produce fx21-events -f '%k %v\n'
    printf 'x\n' | rpk topic produce fx21-events -f '%v\n' ;;
  run2)   # after a restart: a K-2 duplicate and a new K-3
    printf 'K-2 c-dup\nK-3 e\n' | rpk topic produce fx21-events -f '%k %v\n' ;;
  check)
    rpk topic consume fx21-dedup-keys -o start -n 3 -f '%k\n'
    rpk group describe fx21-group ;;
  cleanup)
    rpk group delete fx21-group || true
    rpk topic delete fx21-events fx21-dedup-keys ;;
  *) echo "usage: $0 setup|run1|run2|check|cleanup"; exit 2 ;;
esac
