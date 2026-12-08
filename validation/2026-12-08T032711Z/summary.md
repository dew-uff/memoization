# Validation of the experiments image

- Image: `memoization-experiments:py3.13` (sha256:a3ed3b0c84eada3584af53a7baede4758898fe5b98f32b58763761eeda5e40ee)
- Memoization tool: speedupy 2.0.0rc3
- Repository commit: `aea64a61a80be627bbb3671fc0bd077f601d6595` (the experiments are copied from it), working tree of experiments/ modified
- Started: 2026-12-08T03:27:11+00:00, finished: 2026-12-08T03:41:22+00:00
- Reference configuration: `-H museair -mt 0.01 -s file --mem-arch 2-dict-fast --retrieval-strategy lazy --retrieval-exec-mode sequential`

| Experiment | Input | no-cache (s) | cold (s) | re-exec (s) | calls | too fast | cache files | hits (re-exec) | memoized | Result |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :--- |
| exp1 | 1 | 21.4 | 21.8 | 0.7 | 2 | 0 | 1077 | 2 | yes | pass |
| exp2 | 1 | 25.4 | 28.0 | 4.7 | 2 | 0 | 2 | 2 | yes | pass |
| exp3 | 1 | 32.4 | 32.5 | 33.2 | 1 | 1 | 0 | 0 | no | pass |
| exp4 | 1 | 29.5 | 30.4 | 30.1 | 1 | 1 | 0 | 0 | no | pass |
| exp5 | 1 | 31.1 | 29.2 | 29.2 | 4 | 4 | 0 | 0 | no | pass |
| exp6 | 1 | 26.1 | 26.2 | 0.9 | 1 | 0 | 1 | 1 | yes | pass |
| exp7 | 1 | 40.3 | 42.0 | 8.4 | 2 | 0 | 2 | 2 | yes | pass |
| exp8 | 1 | 28.7 | 27.5 | 4.0 | 1 | 0 | 1 | 1 | yes | pass |
| exp9 | 1 | 69.7 | 73.3 | 4.0 | 1 | 0 | 1 | 1 | yes | pass |

Seconds are wall-clock times of the whole container, not the timing of the evaluation.
