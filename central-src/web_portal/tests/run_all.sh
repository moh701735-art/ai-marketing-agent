#!/usr/bin/env bash
# يشغّل كل اختبارات الموقع + Broker سناب (يحتاج python3 + PostgreSQL محلي للاختبارات db*/bridge). الاستعمال: bash tests/run_all.sh  (من web_portal/)
set -u; cd "$(dirname "$0")/.."; fail=0
for t in tests/test_*.py; do m=$(basename "$t" .py); r=$(python3 -m unittest "tests.$m" 2>&1 | tail -3 | tr '\n' ' '); echo "$m: $r"; case "$r" in *OK*) ;; *) fail=1;; esac; done
cd ..; for m in snap_status.tests.test_p288 broker_snap.tests.test_snapflow broker_snap.tests.test_classify_snap broker_agent.tests.test_p307; do r=$(python3 -m unittest "$m" 2>&1 | tail -3 | tr '\n' ' '); echo "$m: $r"; case "$r" in *OK*) ;; *) fail=1;; esac; done
[ $fail = 0 ] && echo "ALL TESTS OK" || echo "SOME TESTS FAILED"; exit $fail
