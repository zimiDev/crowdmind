"""Process inspection for simulation children left over from an earlier backend."""

import os
import re
import signal
import subprocess
import sys
import time

_SCRIPT = re.compile(r"run_(?:parallel|twitter|reddit)_simulation\.py")


def pid_alive(pid) -> bool:
    """True when ``pid`` is a running (not zombie) process."""

    if type(pid) is not int or pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            return f.read().rsplit(b")", 1)[1].split()[0] != b"Z"
    except (OSError, IndexError):
        return True


def pid_cmdline(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return f.read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        pass
    if sys.platform == "win32":
        return ""
    try:
        return subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            capture_output=True, text=True, timeout=5,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def is_simulation_process(pid, simulation_id: str) -> bool:
    """A live simulation script started for exactly this simulation.

    The command line is checked so a recycled PID is never signalled.
    """

    if not pid_alive(pid) or pid == os.getpid():
        return False
    command = pid_cmdline(pid)
    return bool(_SCRIPT.search(command)) and simulation_id in command


def terminate_orphan(pid: int, timeout: float = 10.0) -> bool:
    """SIGTERM, then SIGKILL, the process group of a verified orphan."""

    def send(sig):
        try:
            if os.getpgid(pid) == pid:  # we start simulations as group leaders
                os.killpg(pid, sig)
            else:
                os.kill(pid, sig)
        except ProcessLookupError:
            pass

    def wait(seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                os.waitpid(pid, os.WNOHANG)  # reap if it is our own child
            except (ChildProcessError, OSError):
                pass
            if not pid_alive(pid):
                return True
            time.sleep(0.1)
        return False

    send(signal.SIGTERM)
    if wait(timeout):
        return True
    send(getattr(signal, "SIGKILL", signal.SIGTERM))
    return wait(5)
