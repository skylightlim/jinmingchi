#!/bin/sh
# session.sh <job:seconds> ...: several jobs (names in jobs/) in one editor with graphics, then closes it and prints what they said
cd "$(dirname "$0")"; for i in 1 2 3 4 5 6 7 8 9 10; do systemctl --user --quiet is-active mh-live.scope || break; sleep 1; done
rm -f out/job.py out/job.done out/live.log; (nohup sh -c './run.sh live.py > out/editor.txt 2>&1' >/dev/null 2>&1 &)
for i in $(seq 90); do grep -qa 'waiting for jobs' out/live.log 2>/dev/null && break; sleep 1; done          # the jobs' own seconds start when the editor is ready
for j in "$@"; do echo "== ${j%%:*}"; ./job.sh jobs/${j%%:*} ${j##*:} | tail -12 | cut -c1-300; done; echo quit > out/job.py; grep -a "\[mh" out/live.log | sed 's/.*Warning: //; s/.*Error: /ERROR /' | cut -c1-260 | tail -40
