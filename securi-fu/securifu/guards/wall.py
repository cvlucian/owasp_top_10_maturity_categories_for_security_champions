"""The wall of Laertes: a house for one command, with one way out, and that leads to the gate.

Laertes starts this file as a program of its own. It moves into new Linux namespaces, closes everything that
leads out of them, gives up all its rights and only then starts the command. When one step fails, nothing
starts. It needs Linux 5.12 or newer on x86_64 or aarch64.
"""

import array
import contextlib
import ctypes
import fcntl
import json
import os
import pathlib
import platform
import pwd
import signal
import socket
import stat
import struct
import subprocess
import sys

from .common import CannotRun, plain

PORT = 8118
HOME = pathlib.Path(__file__).absolute().parents[__name__.count(".")]  # The folder of the package, or securifu.pyz itself.
PROGRAM = HOME if HOME.is_file() else HOME / __name__.partition(".")[0]
BOOT = "import importlib, sys; sys.path.insert(0, sys.argv[1]); sys.exit(importlib.import_module(sys.argv[2]).helper(int(sys.argv[3]), sys.argv[4], sys.argv[5:]))"
MACHINES = {  # The table of system calls, and in it the numbers of socket, socketpair, add_key, request_key and keyctl.
    "x86_64": (0xC000003E, 41, 53, 248, 249, 250),
    "aarch64": (0xC00000B7, 198, 199, 217, 218, 219),
}
READ_ONLY, NO_SUID, NO_DEVICES, NO_PROGRAMS = 1, 2, 4, 8  # The same for mount and mount_setattr.
FRESH = {"/tmp": "mode=1777", "/var/tmp": "mode=1777", "/run": "mode=755", "/dev": "mode=755"}  # Programs meet here. The tool gets new and empty ones.
NEVER = ("/dev", "/etc", "/proc", "/run", "/sys", "/tmp", "/usr", "/var/tmp")  # The tool may not write to all of these.
libc = ctypes.CDLL(None, use_errno=True)


def call(step, name, *args):
    """One call to the system, by its name or its number. When it is refused, the wall is not built."""
    args = [ctypes.c_long(arg) if isinstance(arg, int) else arg for arg in args]
    result = getattr(libc, name)(*args) if isinstance(name, str) else libc.syscall(ctypes.c_long(name), *args)
    if result < 0:
        raise OSError(ctypes.get_errno(), f"{step}: {os.strerror(ctypes.get_errno())}")
    return result


# ---- outside, called by Laertes

def build(command, env, start, write, show, keep):
    """Build the house. Returns the process, the socket of the gate, the line on which "go" starts the command and brings the answer "started", and what this kernel cannot do."""
    if not sys.platform.startswith("linux") or platform.machine() not in MACHINES or struct.calcsize("P") != 8:
        raise CannotRun(f"There is no wall for {plain(platform.platform(terse=True))} on {plain(platform.machine())}. It needs Linux on x86_64 or aarch64. Accept the risk with --no-wall, or use such a machine.")
    homes = [os.environ.get("HOME", "")]
    with contextlib.suppress(KeyError):
        homes.append(pwd.getpwuid(os.getuid()).pw_dir)
    for folder in (start, *write):
        if not folder.is_dir():
            raise CannotRun(f"{folder} is not a folder.")
        for place in (*NEVER, *(os.path.realpath(home) for home in homes if home.startswith("/"))):
            if pathlib.Path(place).is_relative_to(folder) or place in ("/dev", "/proc", "/run", "/sys") and folder.is_relative_to(place):
                raise CannotRun(f"The tool could then change everything in {folder}. Give it a folder of its own, and not in /dev, /proc, /run or /sys.")
    for number in (0, 1, 2):
        with contextlib.suppress(OSError):
            if stat.S_ISDIR(os.fstat(number).st_mode):
                raise CannotRun("The input or output of the tool is a folder, and that is a way around the wall.")
    plan = {"start": str(start), "write": sorted({str(folder) for folder in (start, *write)}), "show": [str(path) for path in show], "keep": [str(path) for path in keep]}
    here, there = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    with there:
        process = subprocess.Popen([sys.executable, "-I", "-B", "-c", BOOT, str(HOME), __name__, str(there.fileno()), json.dumps(plan), *command],
                                   env=env, cwd=start, pass_fds=[there.fileno()], start_new_session=True)
    here.settimeout(30)
    doors = []
    try:
        word, doors, _, _ = socket.recv_fds(here, 1000, 1)
        said = json.loads(here.recv(1000) if doors else word)
    except (OSError, ValueError):
        said = {"wrong": "It gave no answer"}
    if "wrong" in said:
        here.close()
        process.kill()
        process.wait()
        for door in doors:
            os.close(door)
        raise CannotRun(f"The wall could not be built. {plain(said['wrong'], 200)}. Some systems and most containers do not allow it. Use a machine that does, or accept the risk with --no-wall.")
    return process, socket.socket(fileno=doors[0]), here, said["missing"]


# ---- inside

def helper(number, plan, command):
    """The process that makes the house. It stays outside of it, out of sight, and waits for the end."""
    line, plan, uid, gid = socket.socket(fileno=number), json.loads(plan), os.getuid(), os.getgid()
    try:
        call("New namespaces", "unshare", 0x20000 | 0x8000000 | 0x10000000 | 0x20000000 | 0x40000000)  # mounts, messages, users, processes, network
        become(lambda name: os.open(f"/proc/self/{name}", os.O_WRONLY), f"0 {uid} 1", f"0 {gid} 1")  # Terminals need a user 0 while they are made.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as plug:
            fcntl.ioctl(plug, 0x8914, array.array("b", struct.pack("16sh22x", b"lo", 1)))
        with socket.create_server(("127.0.0.1", PORT), backlog=128) as door:
            socket.send_fds(line, [b"door"], [door.fileno()])
        one = os.fork()
        if not one:
            os._exit(number_one(line, plan, command, uid, gid))
    except OSError as problem:
        line.send(json.dumps({"wrong": problem.strerror}).encode())
        return 1
    line.close()
    signal.signal(signal.SIGTERM, lambda *_: signal.setitimer(signal.ITIMER_REAL, 0.7))  # A moment to put things away. Then the house is gone, with everybody in it.
    signal.signal(signal.SIGALRM, lambda *_: tell(one, signal.SIGKILL))
    call("Ties", "prctl", 1, signal.SIGKILL, 0, 0, 0)
    return ended(os.waitpid(one, 0)[1])


def tell(process, number):
    with contextlib.suppress(ProcessLookupError):  # It has gone already.
        os.kill(process, number)


def ended(status):
    code = os.waitstatus_to_exitcode(status)
    return code if code >= 0 else 128 - code


def become(door, users, groups):
    """Say who is who in a new user namespace: one person, and no further groups."""
    for name, text in (("setgroups", "deny"), ("uid_map", users), ("gid_map", groups)):
        with open(door(name), "w") as stream:
            stream.write(text)


def number_one(line, plan, command, uid, gid):
    """The first process in the house. It builds the wall, gives up its rights and starts the tool. When the tool ends, everybody goes."""
    try:
        missing = furnish(plan, uid, gid) + give_up(plan)
        call("Ties", "prctl", 1, signal.SIGKILL, 0, 0, 0)
        call("Ties", "prctl", 4, 0, 0, 0, 0)  # The tool cannot get hold of this process, so it cannot keep it from noticing the end.
        line.send(json.dumps({"missing": missing}).encode())
    except Exception as problem:  # noqa: BLE001
        line.send(json.dumps({"wrong": getattr(problem, "strerror", None) or repr(problem)}).encode())
        return 1
    if line.recv(10) != b"go":
        return 1
    signal.signal(signal.SIGTERM, lambda *_: tell(-1, signal.SIGTERM))
    try:
        tool = subprocess.Popen(command, cwd=plan["start"])
    except OSError as problem:
        line.send(f"{problem.strerror}. Behind the wall /tmp and /run are empty".encode())
        return 127
    line.send(b"started")
    line.close()
    while True:
        pid, status = os.wait()
        if pid == tool.pid:
            return ended(status)


def furnish(plan, uid, gid):
    """Everything is read-only, except the folders of the plan and a few fresh places. Returns what this kernel cannot do."""
    def mount(source, target, kind, flags, data=""):
        call(f"Mount {target}", "mount", os.fsencode(source), os.fsencode(target), kind.encode(), flags, data.encode())

    def tree(path):
        """A handle for a folder or a file as it is now, with everything that is mounted in it."""
        return call(f"Open {path}", 428, -100, os.fsencode(path), 0x88001)

    def place(handle, path):
        call(f"Mount {path}", 429, handle, b"", -100, os.fsencode(path), 4)
        os.close(handle)

    def shut(path, flags, deep=True):
        call(f"Close {path}", 442, -100, os.fsencode(path), 0x8000 if deep else 0, struct.pack("4Q", flags, 0, 0, 0), 32)

    mount("none", "/", "", 0x44000)  # Private: what is mounted outside later does not appear in here.
    outside, nodes = tree("/proc"), {f"/dev/{name}": tree(f"/dev/{name}") for name in ("null", "zero", "full", "random", "urandom", "tty")}
    mine, shown = ({path: tree(path) for path in plan[part]} for part in ("write", "show"))
    shut("/", READ_ONLY | NO_SUID | NO_DEVICES)
    for path, mode in FRESH.items():
        if os.path.isdir(path):
            mount("none", path, "tmpfs", NO_SUID | NO_DEVICES, mode)
    for path, handle in nodes.items():
        open(path, "w").close()
        place(handle, path)
    for path, target in (("/dev/ptmx", "pts/ptmx"), ("/dev/fd", "/proc/self/fd"), ("/dev/stdin", "/proc/self/fd/0"), ("/dev/stdout", "/proc/self/fd/1"), ("/dev/stderr", "/proc/self/fd/2")):
        os.symlink(target, path)
    for path, kind, data in (("/dev/pts", "devpts", "newinstance,ptmxmode=0666,mode=600"), ("/dev/shm", "tmpfs", "mode=1777")):
        os.mkdir(path)
        mount("none", path, kind, NO_SUID | (0 if kind == "devpts" else NO_DEVICES), data)
    for path, handle in shown.items():
        if os.path.exists(path):
            os.close(handle)
        else:  # A fresh place hides it.
            os.makedirs(path if stat.S_ISDIR(os.fstat(handle).st_mode) else os.path.dirname(path), exist_ok=True)
            if not os.path.isdir(path):
                open(path, "w").close()
            place(handle, path)
            shut(path, READ_ONLY | NO_SUID | NO_DEVICES)
    for path, handle in mine.items():  # Outer folders come before inner ones.
        os.makedirs(path, exist_ok=True)
        place(handle, path)
        shut(path, NO_SUID | NO_DEVICES)
    for path in map(pathlib.Path, plan["keep"]):
        steps = [step for step in (*reversed(path.parents), path) if any(step != pathlib.Path(folder) and step.is_relative_to(folder) for folder in mine)]
        for step in steps:  # A folder that something is mounted on cannot be renamed, so nobody can put another one in its place.
            mount(step, step, "", 0x5000)
        if steps:
            shut(path, READ_ONLY)
    for path in ("/dev", "/run"):
        if os.path.isdir(path):
            shut(path, READ_ONLY, deep=False)
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as rows:
        for row in rows:
            point = row.split()[4].encode("utf-8", "surrogateescape").decode("unicode_escape").encode("latin-1").decode("utf-8", "surrogateescape")
            if "rw" in row.split()[5].split(",") and not any(pathlib.Path(point).is_relative_to(place) for place in (*mine, *FRESH)):
                raise OSError(0, f"{point} stayed writable")
    missing = []
    try:
        mount("proc", "/proc", "proc", READ_ONLY | NO_SUID | NO_DEVICES | NO_PROGRAMS)
    except OSError:
        mount("none", "/proc", "tmpfs", READ_ONLY | NO_SUID | NO_DEVICES | NO_PROGRAMS)
        missing.append("This kernel gives no /proc of its own here, so /proc is empty and some tools will not work.")
    call("New namespaces", "unshare", 0x10000000)  # The house now belongs to somebody else, and the tool is an ordinary user in it.
    become(lambda name: os.open(f"self/{name}", os.O_WRONLY, dir_fd=outside), f"{uid} 0 1", f"{gid} 0 1")
    os.close(outside)
    os.chdir(plan["start"])
    return missing


def give_up(plan):
    """No rights, no way to win some, and no system calls that reach around the wall. Returns what this kernel cannot do."""
    missing = []
    for number in range(64):
        if libc.prctl(24, ctypes.c_long(number), ctypes.c_long(0), ctypes.c_long(0), ctypes.c_long(0)):
            break
    call("Rights", "prctl", 38, 1, 0, 0, 0)
    if libc.syscall(ctypes.c_long(444), None, ctypes.c_long(0), ctypes.c_long(1)) < 2:
        missing.append("This kernel has no Landlock, so the tool may write to named pipes that it finds outside /run and /tmp.")
    else:
        write, move = 1 << 1, 1 << 13  # A read-only mount does not stop anybody from writing to a named pipe. Landlock does.
        rules = call("Landlock", 444, struct.pack("Q", write | move), 8, 0)
        for path in (*plan["write"], *filter(os.path.isdir, FRESH)):
            handle = os.open(path, os.O_PATH)
            call("Landlock", 445, rules, 1, struct.pack("=Qi", write | move, handle), 0)
            os.close(handle)
        for number in (0, 1, 2):  # The terminal or the file that the person gave. A pipe needs no rule and is refused here.
            libc.syscall(ctypes.c_long(445), ctypes.c_long(rules), ctypes.c_long(1), struct.pack("=Qi", write, number), ctypes.c_long(0))
        call("Landlock", 446, rules, 0)
        os.close(rules)
    call("Rights", "capset", struct.pack("Ii", 0x20080522, 0), bytes(24))
    rows = system_calls(platform.machine())
    program = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *row) for row in rows))
    call("System calls", "prctl", 22, 2, struct.pack("HxxxxxxP", len(rows), ctypes.addressof(program)), 0, 0)
    if libc.socket(1, 1, 0) >= 0:
        raise OSError(0, "System calls: the filter does not hold")
    return missing


def system_calls(machine):
    """A filter for the kernel. The tool gets internet sockets and pairs of connected ones. It gets no sockets of this machine, because they
    lead to programs outside, no io_uring, because it opens sockets without asking the filter, and no keys of the kernel, because a
    request for one can start a program outside."""
    table, plug, pair, *keys = MACHINES[machine]
    load, equal, least, mask, give = 0x20, 0x15, 0x35, 0x54, 0x06
    allow, end, absent, closed = 0x7FFF0000, 0x80000000, 0x50000 | 38, 0x50000 | 97
    rows = [(load, 0, 0, 4), (equal, 1, 0, table), (give, 0, 0, end), (load, 0, 0, 0)]
    if machine == "x86_64":
        rows += [(least, 0, 1, 0x40000000), (give, 0, 0, absent)]  # A second table with other numbers.
    for number in (425, 426, 427, *keys):
        rows += [(equal, 0, 1, number), (give, 0, 0, absent)]
    rows += [(equal, 0, 6, plug), (load, 0, 0, 16), (equal, 3, 0, 2), (equal, 2, 0, 10), (equal, 1, 0, 16), (give, 0, 0, closed), (give, 0, 0, allow)]
    rows += [(equal, 0, 6, pair), (load, 0, 0, 24), (mask, 0, 0, 15), (equal, 2, 0, 1), (equal, 1, 0, 5), (give, 0, 0, closed), (give, 0, 0, allow)]
    return [*rows, (give, 0, 0, allow)]
