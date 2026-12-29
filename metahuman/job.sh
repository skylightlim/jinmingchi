#!/usr/bin/env bash
# job.sh <job.py> [seconds]: hand a job to the open editor (live.py) and wait for it
j="$(realpath "$1")"; cd "$(dirname "$(realpath "$0")")/out"; rm -f job.done; cp "$j" job.tmp; mv job.tmp job.py
for ((i = 0; i < ${2:-100} * 2; i++)); do [ -f job.done ] && { cat job.done; echo; exit; }; sleep .5; done; echo "still working"
