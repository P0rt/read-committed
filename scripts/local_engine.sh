#!/bin/bash
# Start the open-source Meko engine offline and expose it on a Unix socket.
# Run as root:  unshare --net -- bash scripts/local_engine.sh <data-name> <socket-path> [port]
# Inside a fresh network namespace (loopback only) the engine runs as the unprivileged user mekosb with a
# scrubbed environment; a relay (also mekosb) forwards the Unix socket to the engine's loopback port.
# The script stays in the foreground; Ctrl-C or SIGTERM stops everything.
set -u
NAME=$1; SOCK=$2; PORT=${3:-17801}
SB=/var/lib/meko-sandbox
APP=$SB/app/1.20261207.0/meko-1.20261207.0
HERE=$(cd "$(dirname "$0")" && pwd)

cleanup() { pkill -TERM -u mekosb 2>/dev/null; sleep 2; pkill -KILL -u mekosb 2>/dev/null; rm -f "$SOCK"; }
trap cleanup EXIT INT TERM

asme() {
  setpriv --reuid=mekosb --regid=mekosb --init-groups \
    env -i HOME="$SB" PATH="$APP/bin:/usr/bin:/bin" LANG=C.UTF-8 TERM=dumb NO_COLOR=1 \
      MEKO_HOME="$SB/data/$NAME" MEKO_PORT="$PORT" MEKO_CALL_HOME=false YB_DISABLE_CALLHOME=1 \
      MEKO_UPDATE_AUTO=false MEKO_MODELS_OFFLINE=1 "$@"
}

python3 -I "$HERE/lo_up.py" >/dev/null
mkdir -p "$SB/data/$NAME" && chown mekosb:mekosb "$SB/data/$NAME"
asme meko serve --port "$PORT" --data-dir "$SB/data/$NAME" >"$SB/data/$NAME.serve.log" 2>&1 &
for i in $(seq 1 60); do
  asme curl -s -m 2 "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1 && break; sleep 0.5
done
SOCKDIR=$(dirname "$SOCK"); mkdir -p "$SOCKDIR"; chmod 777 "$SOCKDIR"; rm -f "$SOCK"
asme python3 -I "$HERE/relay.py" "$SOCK" "$PORT" &
sleep 1; chmod 666 "$SOCK" 2>/dev/null
cp "$SB/data/$NAME/client.token" "$SOCK.token" 2>/dev/null && chmod 600 "$SOCK.token"
echo "READY $SOCK"
wait
