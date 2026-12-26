# Validation of the experiments image

- Image: `memoization-experiments:py3.13` (sha256:a3ed3b0c84eada3584af53a7baede4758898fe5b98f32b58763761eeda5e40ee)
- Memoization tool: speedupy 2.0.0rc3
- Servers: mongo:9.0.8@sha256:f3ab7aaf2a3e69494655e418eb450569a0bb6a1a913c3dc624245a0000bfaf4b, mysql:26.10.0@sha256:93c94e990e630c23f5ad4858b2c0484db7679c931b5cde924783c0cdc312223e, memcached:1.6.46@sha256:bb8bea16b4cd536df6d0953ee213ab00efcc9a054b3119992a7f57ba13aa91ff
- Repository commit: `90f644886ae4ebaa6c3166e34751cc5f22a54946` (the experiments are copied from it), working tree modified
- Started: 2026-12-09T12:48:43+00:00, finished: 2026-12-09T15:04:25+00:00

| Experiment | Input | Configuration | cold (s) | re-exec (s) | calls (cold) | too fast | hits (re-exec) | memoized | Result |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: | :---: | :--- |
| exp3 | 1 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp3/in1.txt |
| exp3 | 2 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp3/in2.txt |
| exp3 | 3 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp3/in3.txt |
| exp3 | 4 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp3/in4.txt |
| exp3 | 5 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp3/in5.txt |
| exp4 | 1 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp4/in1.txt |
| exp4 | 2 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp4/in2.txt |
| exp4 | 3 | no-cache | | | | | | | FAIL: no-cache prints something other than /home/user1/Downloads/AvaliacaoExperimental/memoization/results/expected/exp4/in3.txt |
| exp4 | 4 | 0-dict+file+lazy-sequential | 96.6 | 95.2 | 1 | 1 | 0 | no | pass |
| exp4 | 4 | 2-dict-fast+file+lazy-sequential | 95.1 | 94.3 | 1 | 1 | 0 | no | pass |
| exp4 | 4 | memcached-wb+file+lazy-sequential | 101.4 | 97.4 | 1 | 1 | 0 | no | pass |
| exp4 | 5 | 0-dict+file+lazy-sequential | 154.7 | 144.2 | 1 | 1 | 0 | no | pass |
| exp4 | 5 | 2-dict-fast+file+lazy-sequential | 150.7 | 151.2 | 1 | 1 | 0 | no | pass |
| exp4 | 5 | memcached-wb+file+lazy-sequential | 146.1 | 138.8 | 1 | 1 | 0 | no | pass |
| exp5 | 1 | 0-dict+file+lazy-sequential | 31.4 | 30.5 | 4 | 4 | 0 | no | pass |
| exp5 | 1 | 2-dict-fast+file+lazy-sequential | 30.8 | 30.9 | 4 | 4 | 0 | no | pass |
| exp5 | 1 | memcached-wb+file+lazy-sequential | 30.7 | 34.7 | 4 | 4 | 0 | no | pass |
| exp5 | 2 | 0-dict+file+lazy-sequential | 49.4 | 52.2 | 4 | 4 | 0 | no | pass |
| exp5 | 2 | 2-dict-fast+file+lazy-sequential | 52.1 | 50.4 | 4 | 4 | 0 | no | pass |
| exp5 | 2 | memcached-wb+file+lazy-sequential | 50.3 | 51.9 | 4 | 4 | 0 | no | pass |
| exp5 | 3 | 0-dict+file+lazy-sequential | 76.4 | 75.4 | 4 | 4 | 0 | no | pass |
| exp5 | 3 | 2-dict-fast+file+lazy-sequential | 76.9 | 76.2 | 4 | 4 | 0 | no | pass |
| exp5 | 3 | memcached-wb+file+lazy-sequential | 77.5 | 75.9 | 4 | 4 | 0 | no | pass |
| exp5 | 4 | 0-dict+file+lazy-sequential | 130.8 | 116.3 | 4 | 4 | 0 | no | pass |
| exp5 | 4 | 2-dict-fast+file+lazy-sequential | 116.9 | 116.3 | 4 | 4 | 0 | no | pass |
| exp5 | 4 | memcached-wb+file+lazy-sequential | 123.2 | 114.2 | 4 | 4 | 0 | no | pass |
| exp5 | 5 | 0-dict+file+lazy-sequential | 136.9 | 130.8 | 4 | 4 | 0 | no | pass |
| exp5 | 5 | 2-dict-fast+file+lazy-sequential | 131.4 | 132.8 | 4 | 4 | 0 | no | pass |
| exp5 | 5 | memcached-wb+file+lazy-sequential | 127.4 | 136.2 | 4 | 4 | 0 | no | pass |
| exp6 | 1 | 0-dict+file+lazy-sequential | 27.0 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 1 | 2-dict-fast+file+lazy-sequential | 27.1 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 1 | memcached-wb+file+lazy-sequential | 26.8 | 0.7 | 2 | 1 | 1 | yes | pass |
| exp6 | 2 | 0-dict+file+lazy-sequential | 52.8 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 2 | 2-dict-fast+file+lazy-sequential | 54.0 | 0.7 | 2 | 1 | 1 | yes | pass |
| exp6 | 2 | memcached-wb+file+lazy-sequential | 51.3 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 3 | 0-dict+file+lazy-sequential | 75.3 | 0.7 | 2 | 1 | 1 | yes | pass |
| exp6 | 3 | 2-dict-fast+file+lazy-sequential | 75.4 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 3 | memcached-wb+file+lazy-sequential | 76.6 | 0.8 | 2 | 1 | 1 | yes | pass |
| exp6 | 4 | 0-dict+file+lazy-sequential | 102.2 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 4 | 2-dict-fast+file+lazy-sequential | 105.7 | 0.7 | 2 | 1 | 1 | yes | pass |
| exp6 | 4 | memcached-wb+file+lazy-sequential | 109.9 | 0.8 | 2 | 1 | 1 | yes | pass |
| exp6 | 5 | 0-dict+file+lazy-sequential | 126.6 | 0.6 | 2 | 1 | 1 | yes | pass |
| exp6 | 5 | 2-dict-fast+file+lazy-sequential | 131.8 | 0.7 | 2 | 1 | 1 | yes | pass |
| exp6 | 5 | memcached-wb+file+lazy-sequential | 135.7 | 0.9 | 2 | 1 | 1 | yes | pass |
| exp7 | 1 | 0-dict+file+lazy-sequential | 35.6 | 10.0 | 2 | 0 | 2 | yes | pass |
| exp7 | 1 | 2-dict-fast+file+lazy-sequential | 37.8 | 10.8 | 2 | 0 | 2 | yes | pass |
| exp7 | 1 | memcached-wb+file+lazy-sequential | 39.0 | 10.7 | 2 | 0 | 2 | yes | pass |
| exp7 | 2 | 0-dict+file+lazy-sequential | 137.9 | 45.6 | 18 | 0 | 18 | yes | pass |
| exp7 | 2 | 2-dict-fast+file+lazy-sequential | 128.1 | 45.3 | 18 | 0 | 18 | yes | pass |
| exp7 | 2 | memcached-wb+file+lazy-sequential | 129.9 | 46.3 | 18 | 0 | 18 | yes | pass |
| exp7 | 3 | 0-dict+file+lazy-sequential | 236.2 | 83.5 | 34 | 0 | 34 | yes | pass |
| exp7 | 3 | 2-dict-fast+file+lazy-sequential | 226.6 | 78.3 | 34 | 0 | 34 | yes | pass |
| exp7 | 3 | memcached-wb+file+lazy-sequential | 222.1 | 77.3 | 34 | 0 | 34 | yes | pass |
| exp7 | 4 | 0-dict+file+lazy-sequential | 326.1 | 119.6 | 51 | 0 | 51 | yes | pass |
| exp7 | 4 | 2-dict-fast+file+lazy-sequential | 313.2 | 120.9 | 51 | 0 | 51 | yes | pass |
| exp7 | 4 | memcached-wb+file+lazy-sequential | 310.7 | 109.9 | 51 | 0 | 51 | yes | pass |
| exp7 | 5 | 0-dict+file+lazy-sequential | 375.6 | 142.3 | 61 | 0 | 61 | yes | pass |
| exp7 | 5 | 2-dict-fast+file+lazy-sequential | 362.5 | 139.9 | 61 | 0 | 61 | yes | pass |
| exp7 | 5 | memcached-wb+file+lazy-sequential | 367.1 | 142.8 | 61 | 0 | 61 | yes | pass |
| exp8 | 1 | 0-dict+file+lazy-sequential | 35.6 | 4.4 | 1 | 0 | 1 | yes | pass |
| exp8 | 1 | 2-dict-fast+file+lazy-sequential | 34.7 | 4.0 | 1 | 0 | 1 | yes | pass |
| exp8 | 1 | memcached-wb+file+lazy-sequential | 34.1 | 4.1 | 1 | 0 | 1 | yes | pass |
| exp8 | 2 | 0-dict+file+lazy-sequential | 53.2 | 20.4 | 1 | 0 | 1 | yes | pass |
| exp8 | 2 | 2-dict-fast+file+lazy-sequential | 50.5 | 20.3 | 1 | 0 | 1 | yes | pass |
| exp8 | 2 | memcached-wb+file+lazy-sequential | 51.8 | 20.1 | 1 | 0 | 1 | yes | pass |
| exp8 | 3 | 0-dict+file+lazy-sequential | 75.0 | 46.3 | 1 | 0 | 1 | yes | pass |
| exp8 | 3 | 2-dict-fast+file+lazy-sequential | 76.1 | 44.9 | 1 | 0 | 1 | yes | pass |
| exp8 | 3 | memcached-wb+file+lazy-sequential | 73.1 | 42.4 | 1 | 0 | 1 | yes | pass |
| exp8 | 4 | 0-dict+file+lazy-sequential | 99.1 | 67.9 | 1 | 0 | 1 | yes | pass |
| exp8 | 4 | 2-dict-fast+file+lazy-sequential | 94.7 | 64.6 | 1 | 0 | 1 | yes | pass |
| exp8 | 4 | memcached-wb+file+lazy-sequential | 97.9 | 66.2 | 1 | 0 | 1 | yes | pass |
| exp8 | 5 | 0-dict+file+lazy-sequential | 133.3 | 105.7 | 1 | 0 | 1 | yes | pass |
| exp8 | 5 | 2-dict-fast+file+lazy-sequential | 136.8 | 97.3 | 1 | 0 | 1 | yes | pass |
| exp8 | 5 | memcached-wb+file+lazy-sequential | 133.3 | 101.9 | 1 | 0 | 1 | yes | pass |
| exp9 | 1 | 0-dict+file+lazy-sequential | 126.1 | 4.5 | 1 | 0 | 1 | yes | pass |
| exp9 | 1 | 2-dict-fast+file+lazy-sequential | 148.0 | 4.3 | 1 | 0 | 1 | yes | pass |
| exp9 | 1 | memcached-wb+file+lazy-sequential | 126.5 | 4.5 | 1 | 0 | 1 | yes | pass |
| exp9 | 2 | 0-dict+file+lazy-sequential | 190.9 | 3.9 | 1 | 0 | 1 | yes | pass |
| exp9 | 2 | 2-dict-fast+file+lazy-sequential | 192.4 | 4.5 | 1 | 0 | 1 | yes | pass |
| exp9 | 2 | memcached-wb+file+lazy-sequential | 403.6 | 5.4 | 1 | 0 | 1 | yes | pass |
| exp9 | 3 | 0-dict+file+lazy-sequential | 483.0 | 4.6 | 1 | 0 | 1 | yes | pass |
| exp9 | 3 | 2-dict-fast+file+lazy-sequential | 413.0 | 4.5 | 1 | 0 | 1 | yes | pass |
| exp9 | 3 | memcached-wb+file+lazy-sequential | 430.5 | 5.2 | 1 | 0 | 1 | yes | pass |
| exp9 | 4 | 0-dict+file+lazy-sequential | 558.6 | 4.6 | 1 | 0 | 1 | yes | pass |
| exp9 | 4 | 2-dict-fast+file+lazy-sequential | 515.3 | 3.8 | 1 | 0 | 1 | yes | pass |
| exp9 | 4 | memcached-wb+file+lazy-sequential | 403.6 | 4.8 | 1 | 0 | 1 | yes | pass |
| exp9 | 5 | 0-dict+file+lazy-sequential | 672.0 | 4.5 | 1 | 0 | 1 | yes | pass |
| exp9 | 5 | 2-dict-fast+file+lazy-sequential | 493.8 | 3.8 | 1 | 0 | 1 | yes | pass |
| exp9 | 5 | memcached-wb+file+lazy-sequential | 440.9 | 4.6 | 1 | 0 | 1 | yes | pass |

Seconds are wall-clock times of whole containers, unpinned and possibly in parallel: not timings.
