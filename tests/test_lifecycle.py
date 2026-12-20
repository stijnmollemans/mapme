import subprocess
import sys
import threading

from mapme.lifecycle import exit_when_process_ends, process_alive


def test_process_alive_for_self_and_finished_child():
    import os

    assert process_alive(os.getpid())
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    assert not process_alive(child.pid)


def test_watcher_fires_when_parent_ends():
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.3)"])
    fired = threading.Event()
    thread = exit_when_process_ends(child.pid, interval=0.05, on_exit=fired.set)
    child.wait()
    assert fired.wait(timeout=5)
    thread.join(timeout=1)
