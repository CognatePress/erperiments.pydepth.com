# Expected to be killed by run.sh's wall-clock limit (exit 137). Run it with a
# short limit: SANDBOX_TIMEOUT=2 experiments/sandbox/run.sh repro/_smoke/hang.py
import time

from _banner import banner

banner()
time.sleep(3600)
