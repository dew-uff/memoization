# Validation of the experiments image

- Image: `memoization-experiments:py3.13` (sha256:2d61281ea4a2e32a479afc2a582ed38bead402a9626b44ab47c7a7b8823b4723)
- Memoization tool: speedupy 2.0.0rc2
- Repository commit: `aea64a61a80be627bbb3671fc0bd077f601d6595` (the experiments are copied from it), working tree of experiments/ modified
- Started: 2026-12-08T02:37:17+00:00, finished: 2026-12-08T02:51:24+00:00
- Reference configuration: `-H museair -mt 0.01 -s file --mem-arch 2-dict-fast --retrieval-strategy lazy --retrieval-exec-mode sequential`

| Experiment | Input | no-cache (s) | cold (s) | re-exec (s) | calls | too fast | cache files | hits (re-exec) | memoized | Result |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :--- |
| exp1 | 1 | 23.6 | 25.4 | 0.7 | 2 | 0 | 1077 | 2 | yes | pass |
| exp2 | 1 | 25.4 | 27.7 | 4.5 | 2 | 0 | 2 | 2 | yes | pass |
| exp3 | 1 | 32.8 | 33.3 | 32.6 | 1 | 1 | 0 | 0 | no | pass |
| exp4 | 1 | 29.9 | 28.9 | 29.9 | 1 | 1 | 0 | 0 | no | pass |
| exp5 | 1 | 29.5 | 31.0 | 30.1 | 4 | 4 | 0 | 0 | no | pass |
| exp6 | 1 | 25.6 | 25.3 | 0.9 | 1 | 0 | 1 | 1 | yes | pass |
| exp7 | 1 | 40.3 | 41.6 | 8.2 | 2 | 0 | 2 | 2 | yes | pass |
| exp8 | 1 | 27.6 | 26.7 | 4.0 | 1 | 0 | 1 | 1 | yes | pass |
| exp9 | 1 | 67.2 | 68.9 | 3.9 | 1 | 0 | 1 | 1 | yes | pass |

Seconds are wall-clock times of the whole container, not the timing of the evaluation.
