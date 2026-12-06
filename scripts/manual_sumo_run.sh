#!/bin/sh
# AURIS — manual SUMO run with random demand (SCRUM-7, prototype)
#
# Runs the whole chain once: randomTrips (+duarouter) -> sumo -> edgedata-output.xml
# and measures the time of each step (first input for R13: run <= 180 s).
# Placeholder until the real demand model (R2) and the worker runner exist.
#
# Run inside a container that has SUMO and the same mounts as auris-worker:
#   /data    = auris-data (read-write; only jobs/<job_id>/ is written)
#   /config  = config     (read-only)
# Full command and explanation: docs/data-layout.md
#
# Environment (all optional):
#   PERIOD=1.2        seconds between generated trips (lower = more traffic)
#   BEGIN=25200       07:00 in seconds since midnight
#   END=32400         09:00
#   SEED=42
#   JOB_ID=<uuid>     default: a new lowercase UUID (storage rule)

set -eu

PERIOD="${PERIOD:-1.2}"
BEGIN="${BEGIN:-25200}"
END="${END:-32400}"
SEED="${SEED:-42}"
JOB_ID="${JOB_ID:-$(python -c 'import uuid; print(uuid.uuid4())')}"

DATA_DIR="${AURIS_DATA_DIR:-/data}"
CONFIG_DIR="${AURIS_CONFIG_DIR:-/config}"
NET="$DATA_DIR/base_network/base.net.xml"
JOB_DIR="$DATA_DIR/jobs/$JOB_ID"
SUMO_HOME="${SUMO_HOME:-$(python -c 'import sumo; print(sumo.SUMO_HOME)')}"

now() { date +%s.%N; }
elapsed() { python -c "print(f'{$2 - $1:.2f}')"; }

mkdir -p "$JOB_DIR"
cd "$JOB_DIR"
echo "job: $JOB_DIR"
sumo --version | head -n 1

# 1) Random demand: trips spread evenly over the window, mostly entering at the
#    network fringe; --validate drops trips that have no route (dead ends).
#    -r also runs duarouter and writes the routes file.
t0=$(now)
python "$SUMO_HOME/tools/randomTrips.py" \
    -n "$NET" \
    -o trips.trips.xml \
    -r routes.rou.xml \
    -b "$BEGIN" -e "$END" -p "$PERIOD" \
    --seed "$SEED" \
    --fringe-factor 10 \
    --min-distance 300 \
    --validate \
    --remove-loops \
    --trip-attributes 'departLane="best" departSpeed="max"' \
    > randomtrips.log 2>&1
t1=$(now)

# 2) Job-local SUMO config: copy the edge data definition (its output path is
#    relative to the file) and render the template.
cp "$CONFIG_DIR/sumo/edgedata.add.xml" edgedata.add.xml
NET="$NET" BEGIN="$BEGIN" END="$END" SEED="$SEED" CONFIG_DIR="$CONFIG_DIR" python - <<'EOF'
import os
from string import Template
tpl = Template(open(os.path.join(os.environ["CONFIG_DIR"], "sumo", "sumo.sumocfg.template"), encoding="utf-8").read())
out = tpl.substitute(
    net_file=os.environ["NET"],
    route_file="routes.rou.xml",
    begin=os.environ["BEGIN"],
    end=os.environ["END"],
    seed=os.environ["SEED"],
)
with open("sumo.sumocfg", "w", encoding="utf-8", newline="\n") as f:
    f.write(out)
EOF

# 3) Headless simulation
t2=$(now)
sumo -c sumo.sumocfg > sumo.log 2>&1
t3=$(now)

TRIPS=$(grep -c '<vehicle ' routes.rou.xml || true)
cat > timing.txt <<EOF
period_s=$PERIOD
vehicles_routed=$TRIPS
randomtrips_duarouter_s=$(elapsed "$t0" "$t1")
sumo_s=$(elapsed "$t2" "$t3")
total_s=$(elapsed "$t0" "$t3")
EOF
echo "--- timing ---"
cat timing.txt
echo "--- statistics ---"
grep -E '<(vehicles|teleports|vehicleTripStatistics) ' statistics.xml
