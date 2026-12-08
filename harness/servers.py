"""The database servers of the evaluation, in containers.

Each server runs in its own container on the host network (the tool reaches
them as localhost/127.0.0.1 on their default ports), pinned to the servers'
CPU, with the options the tool's own compose.yaml uses so that large cache
entries fit. Unlike that compose.yaml, which keeps the data in tmpfs for its
disposable test servers, MySQL and MongoDB keep it in Docker volumes on disk,
as the file storage does, so that no storage is measured in memory against one
on disk. Redis keeps its default configuration (in memory, with its default
snapshots). Each phase starts the servers it needs with fresh volumes and
removes them at the end.

The images are the newest stable releases when the evaluation was prepared,
pinned by digest.
"""

import subprocess
import time

PREFIX = "memoization-eval-"

SERVERS = {
    "redis": {
        "image": "redis:8.12.1@sha256:0bcd6f821eb9c2f05eb90b2442f3dde12785a76d006f57b1c524a2ced486ff96",
        "args": [],
        "command": ["redis-server", "--proto-max-bulk-len", "1gb"],
        "ready": ["redis-cli", "ping"],
    },
    "mongo": {
        "image": "mongo:9.0.8@sha256:f3ab7aaf2a3e69494655e418eb450569a0bb6a1a913c3dc624245a0000bfaf4b",
        "args": ["--ulimit", "nofile=64000:64000", "-v", f"{PREFIX}mongo:/data/db"],
        "command": [],
        "ready": ["mongosh", "--quiet", "--eval", "db.adminCommand('ping').ok"],
    },
    "mysql": {
        "image": "mysql:26.10.0@sha256:93c94e990e630c23f5ad4858b2c0484db7679c931b5cde924783c0cdc312223e",
        "args": ["-e", "MYSQL_ALLOW_EMPTY_PASSWORD=yes", "-e", "MYSQL_ROOT_HOST=%",
                 "-v", f"{PREFIX}mysql:/var/lib/mysql"],
        "command": ["--max_allowed_packet=1024M"],
        "ready": ["mysqladmin", "ping", "-h", "127.0.0.1", "-uroot", "--silent"],
    },
    "memcached": {
        "image": "memcached:1.6.46@sha256:bb8bea16b4cd536df6d0953ee213ab00efcc9a054b3119992a7f57ba13aa91ff",
        "args": [],
        "command": ["memcached", "-m", "4096", "-I", "1024m"],
        "ready": ["bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/11211 && printf 'version\\r\\n' >&3 "
                                "&& head -c 7 <&3 | grep -q VERSION"],
    },
}  # fmt: skip


def _docker(*args, check=True):
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=check)


def name(server):
    return PREFIX + server


def start(server, cpu=None, timeout=180):
    """Start a server with fresh data, wait until it answers, pin it to cpu."""
    spec = SERVERS[server]
    stop(server)
    _docker("run", "-d", "--name", name(server), "--network", "host", *spec["args"],
            spec["image"], *spec["command"])  # fmt: skip
    deadline = time.monotonic() + timeout
    while _docker("exec", name(server), *spec["ready"], check=False).returncode != 0:
        if time.monotonic() > deadline:
            logs = _docker("logs", "--tail", "30", name(server), check=False)
            raise RuntimeError(f"{server} did not answer in {timeout} s:\n{logs.stdout}{logs.stderr}")
        time.sleep(2)
    if cpu is not None:
        pin(server, cpu)


def pin(server, cpu):
    """Pin every thread of the server's processes to cpu (rootless Docker has
    no cpuset controller; the processes are the user's, so taskset works)."""
    pids = _docker("top", name(server), "-eo", "pid").stdout.split()[1:]
    for pid in pids:
        subprocess.run(["taskset", "-a", "-p", "-c", str(cpu), pid], capture_output=True, check=True)


def stop(server):
    """Remove the server's container and its volume, if any."""
    _docker("rm", "-f", "-v", name(server), check=False)
    _docker("volume", "rm", "-f", f"{PREFIX}{server}", check=False)


def flush_memcached():
    """Empty Memcached: the tool's setup empties the storage servers, but never
    Memcached (its issue #84), so each unit starts from an empty one."""
    _docker("exec", name("memcached"), "bash", "-c",
            "exec 3<>/dev/tcp/127.0.0.1/11211 && printf 'flush_all\\r\\n' >&3 && head -c 2 <&3 | grep -q OK")  # fmt: skip


def versions():
    """The image of each server running, for the records."""
    out = {}
    for server, spec in SERVERS.items():
        if _docker("inspect", name(server), check=False).returncode == 0:
            out[server] = spec["image"]
    return out
