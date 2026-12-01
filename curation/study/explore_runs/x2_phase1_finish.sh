#!/bin/bash
# waits for the Phase 1 queue to end, then runs the analysis (CPU only) and keeps the result in diag/x2_phase1_final.txt
cd "$OPENDUCK_ROOT/diag"
while pgrep -f "[x]2_phase1.py" > /dev/null; do sleep 120; done
{ date; tail -5 ../x2_phase1.out; echo "failures:"; grep -h FAILED ../x2_phase1.out; python3 x2_phase1_an.py; } > x2_phase1_final.txt 2>&1
