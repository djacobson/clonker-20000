#!/bin/bash
# Run from the reviewed checkout after the Pi preflight. Loopback only.
set -eu
umask 077
log=$(mktemp -d)
echo "LG controlled $(git rev-parse HEAD) $(uname -m) $(date -u +%FT%TZ)"
echo "Diagnostics $log"
"$1" -I -c 'import platform,ssl,websockets,cryptography
print("Python",platform.python_version(),ssl.OPENSSL_VERSION,"WS",websockets.__version__,"crypto",cryptography.__version__)'
status=0
total=0
passed=0
case ${2:-transport} in
    transport) suites="test_pointer test_lifecycle" ;;
    picture) suites=test_picture ;;
    application) suites="test_picture test_lg_application" ;;
    *) exit 2 ;;
esac
for suite in $suites; do
    file=$log/$suite
    rc=0
    timeout -k 5 60 "$1" -EsBu -W error::ResourceWarning -W error::DeprecationWarning \
        -m unittest -v "engineering.probes.$suite" >"$file.out" 2>"$file.err" || rc=$?
    cat "$file.err" "$file.out" >"$file"
    count=$(grep -c '^test_' "$file" || :)
    ok=$(grep -Ec '(^| )ok$' "$file.err" || :)
    restored=$(grep -c '^restored ' "$file" || :)
    echo "$suite $(grep '^Ran ' "$file") passed=$ok restored=$restored exit=$rc"
    total=$((total+count))
    passed=$((passed+ok))
    if (( rc || !count || count != ok || restored != count )) ||
        grep -Eq 'ResourceWarning|DeprecationWarning|Task exception|never awaited' "$file"; then
        status=1
        echo "Inspect $file privately" >&2
    fi
done
if [[ $suites == test_picture* ]]; then
    grep -E '^wss? preparation ms' "$log/test_picture.out" || status=1
    if [[ $suites == test_picture ]]; then
        (( total == 13 )) || status=1
    else
        grep '^application 20ms ticks' "$log/test_lg_application.out" || status=1
        (( total == 29 )) || status=1
    fi
else
grep -hE '^ticks |^wss? cold ms' "$log"/test_*.out || status=1
awk '/"event": "correlation"/ && /"tcp_overlap": true/ {
    if (/"phase": "cold"/) cold++
    if (/"phase": "warm"/) warm++
}
END {print "TCP overlap cold",cold,"warm",warm
     if (cold != 4 || warm != 4) exit 1}' "$log/test_lifecycle" || status=1
fi
residual=none
if pgrep -f '^[^ ]*python[0-9.]* .*engineering\.probes\.(test_|discover_lg|register_lg|qualify_lg|den_native)' >"$log/pids"; then
    residual=found
    status=1
    cat "$log/pids"
elif [[ $? != 1 ]]; then
    residual=unknown
    status=1
fi
echo "Passed $passed/$total failed or incomplete $((total-passed)) elapsed ${SECONDS}s residual=$residual exit=$status"
exit "$status"
