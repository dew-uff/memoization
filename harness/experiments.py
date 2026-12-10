"""The nine experiments of the evaluation and the five inputs of each.

The inputs are those of the first run of the evaluation (run.sh of the tag
evaluation-2026-11), ordered by computing effort, from the lightest to the
heaviest. Each experiment runs from
a pristine copy of its folder (git archive of HEAD): the experiments write into
their own folders, and their sources must never change.
"""

from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Experiment:
    id: str
    folder: str  # under experiments/
    script: str
    inputs: List[List[str]]
    workdir: str = ""  # subfolder of the copy where the script runs
    # Shell commands that prepare the copy before the tool's setup, as the
    # experiment's README says; part of the setup, never timed.
    prepare: List[str] = field(default_factory=list)


EXPERIMENTS = [
    Experiment(
        "exp1",
        "01_test_laplace_jacobi",
        "test_laplace_jacobi_param.py",
        [["105", x] for x in ("0.006", "0.002", "0.0006", "0.0003", "0.00008")],
    ),
    Experiment(
        "exp2",
        "02_count_unique_words",
        "count_unique_words_speedupy.py",
        [[f"input1{i}.txt"] for i in range(1, 6)],
    ),
    Experiment(
        "exp3",
        "03_sphere_potentials",
        "sphere_potentials_param.py",
        [[x] for x in ("0.08", "0.039", "0.026", "0.02", "0.0157")],
        # The Cython extension of dnacc, built for the running Python
        # (README.md of the experiment, "Experiment Setup").
        prepare=["cd dnacc && cython generic.pyx && python setup.py build_ext --inplace"],
    ),
    Experiment(
        "exp4",
        "04_metropolis_hastings",
        "metropolis_hastings.py",
        [[x] for x in ("6000000", "11000000", "17000000", "19000000", "29000000")],
    ),
    Experiment(
        "exp5",
        "05_menger_sponge",
        "menger_sponge_speedupy_param.py",
        [[x] for x in ("2400", "3100", "3800", "4750", "5000")],
    ),
    Experiment(
        "exp6",
        "06_eq_solver",
        "eq_solver_speedupy_param.py",
        [["600", x] for x in ("499976", "1000000", "1420000", "1999901", "2499851")],
    ),
    Experiment(
        "exp7",
        "07_squirrel",
        "squirrel_example_param.py",
        [[x] for x in ("1", "17", "33", "50", "60")],
        workdir="notebooks",
        # The mock data cube the example reads (as the first run did).
        prepare=["python simulate_mock_datacube.py"],
    ),
    Experiment(
        "exp8",
        "08_detecting_paleoclimate_transitions",
        "ODP_LERM_param.py",
        [[x] for x in ("1", "130000", "350000", "540000", "820000")],
    ),
    Experiment(
        "exp9",
        "09_MDAnalysis_UserGuide",
        "harmonic_ensemble_similarity_param.py",
        [
            ["backbone"],
            ["backbone or name CG*"],
            ["backbone or name CB or name CG"],
            ["backbone or name CB or name CG or name CD or name CE"],
            [
                "backbone or name CB or name CG or name CD or name CG1 or name CG2 "
                "or name CE or name NZ or (resname PHE TYR TRP and name CZ CE* CD*)"
            ],
        ],
    ),
]
