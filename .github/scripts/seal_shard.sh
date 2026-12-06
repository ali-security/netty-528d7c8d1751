#!/bin/bash
# Sourced by ci-pr.yml. Splits the reactor's tests into shards so each leg's shards fit in
# the fork's 50-minute run window; together the shards cover every module exactly once.
#   $1 = shard name, $2 = repo root as seen by the JVM that runs the tests, $3 = test-filter (may be empty)
# Sets SHARD_MODULES (the -pl list whose tests this shard runs), SHARD_TEST_ARGS and SHARD_DEPS_ARGS.

CORE_MODULES="dev-tools,common,buffer,codec,codec-dns,codec-haproxy,codec-http,codec-http2,codec-memcache,codec-mqtt,codec-redis,codec-smtp,codec-socks,codec-stomp,codec-xml,resolver,resolver-dns,resolver-dns-classes-macos,resolver-dns-native-macos,transport,transport-native-unix-common-tests,transport-native-unix-common,transport-classes-epoll,transport-classes-kqueue,transport-rxtx,transport-sctp,transport-udt,handler-proxy,handler-ssl-ocsp"
INTEGRATION_MODULES="all,transport-native-epoll,transport-native-kqueue,example,testsuite-autobahn,testsuite-http2,testsuite-osgi,testsuite-shading,testsuite-native,testsuite-native-image,testsuite-native-image-client,testsuite-native-image-client-runtime-init,transport-blockhound-tests,microbench,bom"

SHARD_TEST_ARGS=""
# Dependency-install pass: skip test execution only. -DskipTests is not used because it activates the
# skipTests profiles (testsuite-native drops its epoll/kqueue deps and fails to compile); the
# integration-suite flags keep that pass from running suites the shard's own pass runs.
SHARD_DEPS_ARGS="-Dmaven.test.skip.exec=true -DskipOsgiTestsuite=true -DskipHttp2Testsuite=true -DskipAutobahnTestsuite=true"
case "$1" in
  core) SHARD_MODULES="$CORE_MODULES" ;;
  handler) SHARD_MODULES="handler" ;;
  testsuite-sslecho) SHARD_MODULES="testsuite"; SHARD_TEST_ARGS="-Dtest=SocketSslEchoTest" ;;
  testsuite-rest) SHARD_MODULES="testsuite"; SHARD_TEST_ARGS="-Dsurefire.excludesFile=$2/.github/scripts/seal_sslecho_excludes.txt" ;;
  integration) SHARD_MODULES="$INTEGRATION_MODULES" ;;
  *) echo "unknown shard: $1"; exit 1 ;;
esac

if [ -n "$3" ]; then
  SHARD_TEST_ARGS="-Dtest=${3// /,} -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false"
fi
echo "shard $1: modules=$SHARD_MODULES test-args=$SHARD_TEST_ARGS"
