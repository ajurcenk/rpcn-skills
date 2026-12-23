#!/usr/bin/env bash
# Delivery-guarantee crash test for ktable-markers-batched.yaml (story 19, "Delivery guarantee").
#   1. run ktable-markers-batched.main-down.yaml (main output rejects everything)
#   2. produce one new record; wait until its main-output write has failed
#   3. kill -9 (a crash while the write is still being retried)
#   4. check whether the record's key reached the dedup topic
#   5. run the normal ktable-markers-batched.yaml (main output back) and wait for the record
# Expected: PATTERN=fan_out_sequential -> key not published, record written after the restart.
#           PATTERN=fan_out            -> key published, record dropped as a repeat: lost.
# After the kill -9 the group keeps the dead member's partitions until its session times out,
# so step 5 can take about 45-50 s.
#
# Usage: ./crash-test.sh fan_out_sequential|fan_out     (run from this folder; a local broker)
#   RPCN = Redpanda Connect command (default: rpk connect)
# Creates fx19-events, fx19-dedup-keys and group fx19-group, and deletes exactly those at the end.
set -uo pipefail
PATTERN=${1:?usage: $0 fan_out_sequential|fan_out}
RPCN=${RPCN:-rpk connect}
export SOURCE_TOPIC=fx19-events DEDUP_TOPIC=fx19-dedup-keys CONSUMER_GROUP=fx19-group PATTERN
KEY="K-CRASH-$PATTERN"; LOG=$(mktemp -d)
wait_for() { for _ in $(seq 1 "$3"); do grep -q -- "$2" "$1" && return 0; sleep 1; done; return 1; }
haskey() { local n; n=$(rpk topic describe "$DEDUP_TOPIC" -p | awk 'NR>1{s+=$NF}END{print s+0}'); [ "$n" -eq 0 ] && { echo 0; return; }; timeout 30 rpk topic consume "$DEDUP_TOPIC" -o start -n "$n" -f '%k\n' | grep -c -x "$KEY"; }

rpk topic create "$SOURCE_TOPIC" -p 3 >/dev/null
rpk topic create "$DEDUP_TOPIC" -p 3 -c cleanup.policy=compact,delete -c retention.ms=86400000 >/dev/null

$RPCN run ktable-markers-batched.main-down.yaml > "$LOG/down.log" 2>&1 & P=$!
wait_for "$LOG/down.log" 'dedup cache ready' 60
printf '%s record\n' "$KEY" | rpk topic produce "$SOURCE_TOPIC" -f '%k %v\n' >/dev/null
wait_for "$LOG/down.log" 'main output down' 120; sleep 3
kill -9 $P; wait $P 2>/dev/null
echo "[$PATTERN] main-output failures logged: $(grep -c 'main output down' "$LOG/down.log"); key in dedup topic: $(haskey)"

HTTP_PORT=4225 $RPCN run ktable-markers-batched.yaml > "$LOG/restart.log" 2>&1 & P=$!
for _ in $(seq 1 90); do [ "$(grep -vc 'level=' "$LOG/restart.log")" -ge 1 ] && break; sleep 1; done
kill $P; wait $P 2>/dev/null
OUT=$(grep -v 'level=' "$LOG/restart.log" | tr '\n' ' ')
echo "[$PATTERN] after the restart, written: ${OUT:-nothing (record lost)}"

rpk group delete "$CONSUMER_GROUP" >/dev/null; rpk topic delete "$SOURCE_TOPIC" "$DEDUP_TOPIC" >/dev/null
echo "logs: $LOG"
