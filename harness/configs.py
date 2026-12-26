"""The configurations of the evaluation, phase by phase.

The evaluation compares the approaches of one component at a time, in three
phases, each run with the approach the earlier phases chose:

  1. memory architecture: no-cache and the three memory architectures, with
     the file storage and lazy-sequential retrieval;
  2. storage: the five storages, with the memory architecture phase 1 chose;
  3. retrieval strategy: the three sequential strategies, with the memory
     architecture and the storage phases 1 and 2 chose.

The choice between phases is the authors': the statistical analysis of the
article (Friedman, Wilcoxon with Holm, rank-biserial) and the average rank, by
the rule in REPRODUCING.md. It is passed to the harness explicitly (--mem-arch,
--storage) and recorded with the results.

A configuration is identified by its options (config_id), so each distinct one
runs once: the run of the approach a phase chose is the one the next phase
reuses (the file storage of phase 2 is the chosen memory architecture of phase
1), and no-cache runs in phase 1 only.

The memory architectures are one per family: no data structure (every lookup
reads the storage), one dictionary approach (2-dict-fast, the most promising of
the first run) and one Memcached approach (write-back, which persists at the
end of the execution as 2-dict-fast does, so the two differ only in where the
in-memory structure lives). Every storage of the first run stays: they had the
largest effect on performance. The retrieval strategies run sequentially only:
loading the cache in a thread showed no gain in the first run of the evaluation
(the GIL), and the tool keeps that mode frozen, as beta.
"""

COMMON = ["-H", "museair", "-mt", "0.01"]
NO_CACHE = "no-cache"

MEM_ARCHS = ["0-dict", "2-dict-fast", "memcached-wb"]
STORAGES = ["file", "sqlite", "redis", "mongo-gridfs", "mysql"]
RETRIEVAL_STRATEGIES = ["lazy", "function", "eager"]

# The fixed values of phase 1, and of phase 2 for the retrieval strategy.
PHASE1_STORAGE = "file"
DEFAULT_RETRIEVAL = "lazy"

# Server each option needs on the host (setup with it erases the server's data).
SERVERS = {"memcached-wb": "memcached", "redis": "redis", "mongo-gridfs": "mongo", "mysql": "mysql"}


def config_id(mem_arch, storage, retrieval):
    return f"{mem_arch}+{storage}+{retrieval}-sequential"


def options(cid):
    """The command-line options of a configuration (None for no-cache)."""
    if cid == NO_CACHE:
        return None
    mem_arch, storage, retrieval = cid.removesuffix("-sequential").split("+")
    return COMMON + [
        "-s", storage,
        "--mem-arch", mem_arch,
        "--retrieval-strategy", retrieval,
        "--retrieval-exec-mode", "sequential",
    ]  # fmt: skip


def storage_of(cid):
    return "file" if cid == NO_CACHE else cid.split("+")[1]


def servers_of(cid):
    """The servers a configuration needs."""
    if cid == NO_CACHE:
        return []
    mem_arch, storage, _ = cid.split("+")
    return [SERVERS[x] for x in (mem_arch, storage) if x in SERVERS]


def phase_configs(phase, mem_arch=None, storage=None):
    """The configurations a phase compares, no-cache first."""
    if phase == "memarch":
        return [NO_CACHE] + [config_id(m, PHASE1_STORAGE, DEFAULT_RETRIEVAL) for m in MEM_ARCHS]
    if phase == "storage":
        if mem_arch not in MEM_ARCHS:
            raise SystemExit(f"--mem-arch: the memory architecture phase 1 chose, one of {MEM_ARCHS}")
        return [NO_CACHE] + [config_id(mem_arch, s, DEFAULT_RETRIEVAL) for s in STORAGES]
    if phase == "retrieval":
        if mem_arch not in MEM_ARCHS or storage not in STORAGES:
            raise SystemExit("--mem-arch and --storage: the choices of phases 1 and 2")
        return [NO_CACHE] + [config_id(mem_arch, storage, r) for r in RETRIEVAL_STRATEGIES]
    raise SystemExit(f"unknown phase {phase!r}: memarch, storage or retrieval")


# The reference configuration of the validation: the expected choices.
REFERENCE = config_id("2-dict-fast", "file", "lazy")
