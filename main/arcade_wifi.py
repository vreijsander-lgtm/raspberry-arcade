"""
Keeps an arcade Pi on the arcade's own Wi-Fi (made by the host Pi) while the
arcade is running, so nobody has to pick the network by hand.

run.sh already joins the arcade Wi-Fi when the arcade starts. But when the host
is switched on LATER, the arcade would stay on its normal Wi-Fi. This watcher
runs join_arcade_wifi.sh in the background every so often (and right away when
you open MULTIPLAYER > JOIN A GAME), so the arcade switches over by itself.

It never switches in the middle of a multiplayer game (busy() says so), and it
does nothing on a PC, on the host Pi, or with "arcade_wifi": false in config.json.
"""
import os
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "join_arcade_wifi.sh")
LOG = os.path.join(HERE, "update.log")
EVERY = 45          # seconds between checks


def available():
    """Only on a Linux Pi with NetworkManager and the join script."""
    return (sys.platform.startswith("linux") and os.path.exists(SCRIPT)
            and shutil.which("nmcli") is not None and shutil.which("bash") is not None)


class WifiWatcher:
    def __init__(self, busy):
        self.busy = busy                      # function: True = don't switch now
        self.wake = threading.Event()
        self.stopped = False
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        if available():
            self.thread.start()

    def check_now(self):
        self.wake.set()

    def stop(self):
        self.stopped = True
        self.wake.set()

    def _loop(self):
        self.wake.wait(EVERY)                 # run.sh just checked at start-up
        while not self.stopped:
            self.wake.clear()
            if not self.busy():
                self._check()
            self.wake.wait(EVERY)

    def _check(self):
        try:
            out = subprocess.run(["bash", SCRIPT], capture_output=True,
                                 text=True, timeout=90).stdout
        except (OSError, subprocess.SubprocessError):
            return
        # only log when something happened (not every "not around" check)
        lines = [l for l in out.splitlines() if "joining" in l or "could not" in l
                 or "saved" in l or (l.startswith("Arcade Wi-Fi: connected") and "joining" in out)]
        if lines:
            try:
                with open(LOG, "a", encoding="utf-8") as f:
                    for l in lines:
                        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), l))
            except OSError:
                pass
