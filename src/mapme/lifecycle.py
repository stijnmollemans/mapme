"""Stop the server when the desktop app that started it is gone.

The desktop app passes its own PID. If the app crashes or is killed, the sidecar would otherwise
keep running in the background; this watcher ends it.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from collections.abc import Callable


def process_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def exit_when_process_ends(
    pid: int,
    interval: float = 1.0,
    on_exit: Callable[[], None] = lambda: os._exit(0),
) -> threading.Thread:
    def watch() -> None:
        while process_alive(pid):
            time.sleep(interval)
        on_exit()

    thread = threading.Thread(target=watch, name="mapme-parent-watch", daemon=True)
    thread.start()
    return thread
