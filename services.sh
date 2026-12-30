#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
mkdir -p .local
cd .local
if [ "${1:-start}" = stop ]; then
 redis-cli -s "$PWD/redis.sock" shutdown nosave
 pg_ctl -D db stop
 exit
fi
test -f db/PG_VERSION || initdb -D db -A trust --encoding=UTF8 --locale=C
pg_ctl -D db status >/dev/null || pg_ctl -D db -l postgres.log -o "-k '$PWD' -h ''" start
redis-cli -s "$PWD/redis.sock" ping 2>/dev/null || redis-server --port 0 --unixsocket "$PWD/redis.sock" --save "" --daemonize yes --pidfile "$PWD/redis.pid" --logfile "$PWD/redis.log"
