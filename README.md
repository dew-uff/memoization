# memoization

This repository contains all the resources needed to reproduce the experimental analyses performed in the article.

Everything runs in one Docker image (Python 3.13, every package pinned with its hash), with a single command per phase: [`REPRODUCING.md`](REPRODUCING.md) describes each step, from building the image to the processed results. The first evaluation of the article (November 2026, SpeeduPy 1.7.0, scripts `run.sh` and the logs of its runs) is kept in the tag [`evaluation-2026-11`](https://github.com/dew-uff/memoization/tree/evaluation-2026-11).

The memoization tool evaluated is [SpeeduPy](https://github.com/dew-uff/speedupy), installed in the image as `docker/requirements-speedupy.txt` pins it.

## Where the experiments come from

The real-world scripts in `experiments/` were adapted from the following repositories:

- [SpeeduPy Experiments](https://github.com/dew-uff/speedupy_experiments) (SPEEDUPY_EXPS_REPO)
- [DNACC](https://github.com/JoaoLopez/DNACC-with-speedupy) (DNACC_REPO)
- [Menger Sponge](https://github.com/JoaoLopez/menger-sponge-with-speedupy) (MENGER_SPONGE_REPO)

## Experiment Folder Mapping

The following table maps the real-world scripts to their corresponding experiment folders:

|           Experiment Name          | Folder Path |
|:----------------------------------:|:-----------------------:|
|    Test Laplace Jacobi             | [SPEEDUPY_EXPS_REPO/04benchproglangs/04benchpl_exp09_iterative_solver_jacobi_OK/](https://github.com/dew-uff/speedupy_experiments/tree/main/04benchproglangs/04benchpl_exp09_iterative_solver_jacobi_OK) |
|    Count Unique Words              | [SPEEDUPY_EXPS_REPO/04benchproglangs/04benchpl_exp03_count_unique_words_OK/](https://github.com/dew-uff/speedupy_experiments/tree/main/04benchproglangs/04benchpl_exp03_count_unique_words_OK) |
|    Sphere Potentials               | [DNACC_REPO/adapted_for_speedupy/examples/sphere_potentials/](https://github.com/JoaoLopez/DNACC-with-speedupy/tree/master/adapted_for_speedupy/examples/sphere_potentials) |
|    Metropolis Hastings             | [SPEEDUPY_EXPS_REPO/04benchproglangs/04benchpl_exp07_metropolis_hastings/](https://github.com/dew-uff/speedupy_experiments/tree/main/04benchproglangs/04benchpl_exp07_metropolis_hastings) |
|    Menger Sponge                   | [MENGER_SPONGE_REPO/](https://github.com/JoaoLopez/menger-sponge-with-speedupy) |
|    Eq Solver                       | [SPEEDUPY_EXPS_REPO/05msrgithubexps/05msrgithubexps_exp03_eq_solver/](https://github.com/dew-uff/speedupy_experiments/tree/main/05msrgithubexps/05msrgithubexps_exp03_eq_solver) |
|    Squirrel                        | [SQUIRREL_REPO](https://github.com/JoaoLopez/squirrel-with-s) |
| Detecting Paleoclimate Transitions | [PALEOCLIMATE_REPO](https://github.com/JoaoLopez/Detecting_Paleoclimate_Transitions_with_LERM-with-s) |
|    MDAnalysis                      | [MD_ANALYSIS_REPO/doc/source/examples/analysis/trajectory_similarity/](https://github.com/JoaoLopez/MDAnalysis-UserGuide-with-s/blob/develop/doc/source/examples/analysis/trajectory_similarity/) |
