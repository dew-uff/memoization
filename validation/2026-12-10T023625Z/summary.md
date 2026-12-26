# Validation of the experiments image

- Image: `memoization-experiments:py3.13` (sha256:a3ed3b0c84eada3584af53a7baede4758898fe5b98f32b58763761eeda5e40ee)
- Memoization tool: speedupy 2.0.0rc3
- Servers: memcached:1.6.46@sha256:bb8bea16b4cd536df6d0953ee213ab00efcc9a054b3119992a7f57ba13aa91ff
- Repository commit: `90f644886ae4ebaa6c3166e34751cc5f22a54946` (the experiments are copied from it), working tree modified
- Started: 2026-12-10T02:36:25+00:00, finished: 2026-12-10T03:39:18+00:00

| Experiment | Input | Configuration | cold (s) | re-exec (s) | calls (cold) | too fast | hits (re-exec) | memoized | Result |
| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: | :---: | :--- |
| exp1 | 1 | 0-dict+file+lazy-sequential | 25.5 | 0.5 | 1078 | 1 | 2 | yes | pass |
| exp1 | 1 | 2-dict-fast+file+lazy-sequential | 26.8 | 0.5 | 1078 | 1 | 2 | yes | pass |
| exp1 | 1 | memcached-wb+file+lazy-sequential | 28.6 | 0.6 | 1078 | 1 | 2 | yes | pass |
| exp1 | 2 | 0-dict+file+lazy-sequential | 49.9 | 0.6 | 2036 | 1 | 2 | yes | pass |
| exp1 | 2 | 2-dict-fast+file+lazy-sequential | 49.7 | 0.5 | 2036 | 1 | 2 | yes | pass |
| exp1 | 2 | memcached-wb+file+lazy-sequential | 49.9 | 0.5 | 2036 | 1 | 2 | yes | pass |
| exp1 | 3 | 0-dict+file+lazy-sequential | 75.3 | 0.6 | 3132 | 1 | 2 | yes | pass |
| exp1 | 3 | 2-dict-fast+file+lazy-sequential | 77.2 | 0.5 | 3132 | 1 | 2 | yes | pass |
| exp1 | 3 | memcached-wb+file+lazy-sequential | 79.4 | 0.5 | 3132 | 1 | 2 | yes | pass |
| exp1 | 4 | 0-dict+file+lazy-sequential | 91.9 | 0.5 | 3765 | 1 | 2 | yes | pass |
| exp1 | 4 | 2-dict-fast+file+lazy-sequential | 92.4 | 0.5 | 3765 | 1 | 2 | yes | pass |
| exp1 | 4 | memcached-wb+file+lazy-sequential | 94.1 | 0.5 | 3765 | 1 | 2 | yes | pass |
| exp1 | 5 | 0-dict+file+lazy-sequential | 117.0 | 0.5 | 4972 | 1 | 2 | yes | pass |
| exp1 | 5 | 2-dict-fast+file+lazy-sequential | 125.0 | 0.5 | 4972 | 1 | 2 | yes | pass |
| exp1 | 5 | memcached-wb+file+lazy-sequential | 121.1 | 0.6 | 4972 | 1 | 2 | yes | pass |
| exp2 | 1 | 0-dict+file+lazy-sequential | 34.8 | 5.3 | 3 | 1 | 2 | yes | pass |
| exp2 | 1 | 2-dict-fast+file+lazy-sequential | 36.0 | 5.4 | 3 | 1 | 2 | yes | pass |
| exp2 | 1 | memcached-wb+file+lazy-sequential | 35.1 | 5.2 | 3 | 1 | 2 | yes | pass |
| exp2 | 2 | 0-dict+file+lazy-sequential | 71.9 | 10.3 | 3 | 1 | 2 | yes | pass |
| exp2 | 2 | 2-dict-fast+file+lazy-sequential | 70.9 | 10.3 | 3 | 1 | 2 | yes | pass |
| exp2 | 2 | memcached-wb+file+lazy-sequential | 69.9 | 10.6 | 3 | 1 | 2 | yes | pass |
| exp2 | 3 | 0-dict+file+lazy-sequential | 91.8 | 13.8 | 3 | 1 | 2 | yes | pass |
| exp2 | 3 | 2-dict-fast+file+lazy-sequential | 93.4 | 13.2 | 3 | 1 | 2 | yes | pass |
| exp2 | 3 | memcached-wb+file+lazy-sequential | 91.3 | 13.3 | 3 | 1 | 2 | yes | pass |
| exp2 | 4 | 0-dict+file+lazy-sequential | 115.7 | 16.7 | 3 | 1 | 2 | yes | pass |
| exp2 | 4 | 2-dict-fast+file+lazy-sequential | 120.3 | 16.9 | 3 | 1 | 2 | yes | pass |
| exp2 | 4 | memcached-wb+file+lazy-sequential | 118.9 | 16.6 | 3 | 1 | 2 | yes | pass |
| exp2 | 5 | 0-dict+file+lazy-sequential | 158.0 | 22.1 | 3 | 1 | 2 | yes | pass |
| exp2 | 5 | 2-dict-fast+file+lazy-sequential | 158.4 | 22.3 | 3 | 1 | 2 | yes | pass |
| exp2 | 5 | memcached-wb+file+lazy-sequential | 155.1 | 21.8 | 3 | 1 | 2 | yes | pass |
| exp3 | 1 | 0-dict+file+lazy-sequential | 38.9 | 39.6 | 1 | 1 | 0 | no | pass |
| exp3 | 1 | 2-dict-fast+file+lazy-sequential | 39.4 | 39.7 | 1 | 1 | 0 | no | pass |
| exp3 | 1 | memcached-wb+file+lazy-sequential | 40.8 | 42.4 | 1 | 1 | 0 | no | pass |
| exp3 | 2 | 0-dict+file+lazy-sequential | 79.4 | 81.0 | 1 | 1 | 0 | no | pass |
| exp3 | 2 | 2-dict-fast+file+lazy-sequential | 82.5 | 80.2 | 1 | 1 | 0 | no | pass |
| exp3 | 2 | memcached-wb+file+lazy-sequential | 81.4 | 77.3 | 1 | 1 | 0 | no | pass |
| exp3 | 3 | 0-dict+file+lazy-sequential | 117.6 | 114.6 | 1 | 1 | 0 | no | pass |
| exp3 | 3 | 2-dict-fast+file+lazy-sequential | 117.6 | 112.4 | 1 | 1 | 0 | no | pass |
| exp3 | 3 | memcached-wb+file+lazy-sequential | 119.6 | 118.2 | 1 | 1 | 0 | no | pass |
| exp3 | 4 | 0-dict+file+lazy-sequential | 156.5 | 155.8 | 1 | 1 | 0 | no | pass |
| exp3 | 4 | 2-dict-fast+file+lazy-sequential | 158.7 | 154.0 | 1 | 1 | 0 | no | pass |
| exp3 | 4 | memcached-wb+file+lazy-sequential | 157.2 | 163.7 | 1 | 1 | 0 | no | pass |
| exp3 | 5 | 0-dict+file+lazy-sequential | 195.1 | 186.2 | 1 | 1 | 0 | no | pass |
| exp3 | 5 | 2-dict-fast+file+lazy-sequential | 203.4 | 218.6 | 1 | 1 | 0 | no | pass |
| exp3 | 5 | memcached-wb+file+lazy-sequential | 225.9 | 183.9 | 1 | 1 | 0 | no | pass |
| exp4 | 1 | 0-dict+file+lazy-sequential | 41.3 | 39.3 | 1 | 1 | 0 | no | pass |
| exp4 | 1 | 2-dict-fast+file+lazy-sequential | 37.0 | 40.6 | 1 | 1 | 0 | no | pass |
| exp4 | 1 | memcached-wb+file+lazy-sequential | 38.4 | 39.9 | 1 | 1 | 0 | no | pass |
| exp4 | 2 | 0-dict+file+lazy-sequential | 67.3 | 75.4 | 1 | 1 | 0 | no | pass |
| exp4 | 2 | 2-dict-fast+file+lazy-sequential | 84.0 | 89.2 | 1 | 1 | 0 | no | pass |
| exp4 | 2 | memcached-wb+file+lazy-sequential | 63.9 | 83.3 | 1 | 1 | 0 | no | pass |
| exp4 | 3 | 0-dict+file+lazy-sequential | 110.9 | 122.1 | 1 | 1 | 0 | no | pass |
| exp4 | 3 | 2-dict-fast+file+lazy-sequential | 131.6 | 100.2 | 1 | 1 | 0 | no | pass |
| exp4 | 3 | memcached-wb+file+lazy-sequential | 120.0 | 110.4 | 1 | 1 | 0 | no | pass |
| exp4 | 4 | 0-dict+file+lazy-sequential | 137.7 | 131.2 | 1 | 1 | 0 | no | pass |
| exp4 | 4 | 2-dict-fast+file+lazy-sequential | 148.8 | 119.4 | 1 | 1 | 0 | no | pass |
| exp4 | 4 | memcached-wb+file+lazy-sequential | 128.8 | 124.0 | 1 | 1 | 0 | no | pass |
| exp4 | 5 | 0-dict+file+lazy-sequential | 208.0 | 198.2 | 1 | 1 | 0 | no | pass |
| exp4 | 5 | 2-dict-fast+file+lazy-sequential | 210.8 | 199.2 | 1 | 1 | 0 | no | pass |
| exp4 | 5 | memcached-wb+file+lazy-sequential | 183.3 | 174.2 | 1 | 1 | 0 | no | pass |

Seconds are wall-clock times of whole containers, unpinned and possibly in parallel: not timings.
