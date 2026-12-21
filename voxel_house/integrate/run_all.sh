#!/bin/bash
cd /home/claude/vh
P=/opt/bvenv/bin/python
$P assemble.py --mode day --render all --res 960 --samples 32 --ev-bias -0.5 --out out/final > out/log_day.txt 2>&1
$P assemble.py --mode evening --render all --res 960 --samples 48 --out out/final > out/log_evening.txt 2>&1
$P assemble.py --mode golden --render cam_great_wide,cam_loft_down,cam_nook --res 960 --samples 32 --out out/final > out/log_golden.txt 2>&1
echo DONE > out/final/DONE
