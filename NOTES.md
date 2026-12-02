# Notes

The solution starts with a complete thumbnail-based ordering and attempts to improve it using sparse optical flow across triples. Every input filename is retained. Output direction can be reversed.

## Motion and search

Detect Shi–Tomasi corners in a spatial grid on the middle frame, track them into both neighbors with pyramidal Lucas–Kanade, and check the return tracks. Compare the two forward displacement vectors on the same points. Pair tracks and triple scores are cached with bounded storage.

Smoothness uses an exponential squared displacement-error penalty normalized by the image diagonal. Coherent median translation contributes global evidence. Local motion relative to that translation contributes regional evidence. The regional aggregation retains the least smooth quarter of tracked points per cell and blends the regional mean with its least smooth quarter, so a small moving object can affect the score.

Observation confidence uses reliable-track fraction, spatial coverage, and median return error. The motion contribution is `confidence * (2 * smoothness - 1)`, with a weak normalized-displacement penalty. Completed orders sum all consecutive triples and use thumbnail similarity as a tie-break. This is a heuristic score, with no probabilistic calibration.

Every frame is considered as a possible starting center until the seed-phase budget expires. Nearest thumbnails shortlist neighbor pairs. Several starting triples feed a beam that grows at both ends. Missing motion evidence allows separate fragments, joined at their endpoints. Provisional joins are scored before beam pruning, including cross-fragment triples. Relocation and segment-reversal refinement accept only objective improvements.

## Experiments

The tuning set contains deterministic pans, foreground motion, bounces, repeated frames during stops, cuts, skipped frames, variable apparent speed, and an excerpt of Big Buck Bunny. Held-out synthetic scenes use separate seeds, and the held-out existing-video excerpt comes from Sintel. Separate counts from one source always stay in the same split.

On the initial 30-frame tuning set, `k=4` and beam width 4 matched the quality of `k=8` and beam width 8 while using less work on straightforward clips. These smaller values are the defaults. A smaller smoothness scale of 0.003 reduced bounce recovery, so the default scale stays at 0.015. Default maximum tracking dimension is 320 pixels. Thresholds and limits are configurable.

After correcting the turning frame, a tuning-only sensitivity check at a ten-second budget confirmed that confidence thresholds 0.15 and 0.30 gave the same sampled quality, while scale 0.003 again reduced bounce recovery. The comparisons are saved in `benchmarks/tuning-sensitivity.json`. Held-out results were not used to choose these settings.

Final container measurements are saved in `benchmarks/results.json`. All measured containers run with no network, one CPU, and a 1 GiB limit. The default process budget is 60 seconds, including Python startup/imports, with a two-second finalization reserve. Container startup adds wall-clock overhead.

The final held-out report contains nine runs at 30, 100, and 300 frames. Maximum measured startup-to-output wall time was 58.55 seconds and maximum process RSS was 93.90 MiB. At 300 frames, pan and foreground motion recovered all neighbors and the full order. Sintel recovered 86.96% of neighbors. These are measurements on this machine and corpus.

The corrected 30-frame edge cases are in `benchmarks/edge-results.json`. Bounce recovery was 27.59%, improving from 6.90% for the thumbnail fallback, but the true turning triple never survived in the retained beam. Stop/repeat recovery was 44.83%, falling from the correct thumbnail/search order during refinement. That example directly demonstrates a mismatch between the smoothness objective and chronology.

## Remaining failures

Smoothness can favor an incorrect path around an abrupt direction change or reorder repeated frames around a stop. An improved objective can reduce true adjacency recovery. Local evaluation treats identical pixels as interchangeable, preserving multiplicity, but that does not make all placements of repeated frames correct.

Independent shots can lack evidence of their relative chronology. Fast motion, occlusion, textureless scenes, camera rotation, and repeated views can defeat the tracker or shortlist. The background estimate is translation-based. Time direction and semantic event ordering remain unresolved. The digits example checks the I/O contract and does not have a motion-based reason to follow numerical order.

The budget is cooperative, so decoding and one OpenCV call cannot be interrupted halfway. Very large source images or much longer clips can exceed the development targets. The fallback remains a complete filename permutation when optional search runs out of time. PNG headers and dimensions are checked before search. Full pixel decoding is lazy, so pixel-stream corruption in an image never reached before the deadline can remain undetected. Corruption encountered while decoding and inconsistent dimensions fail validation.

The existing-video benchmarks are animations, so live-action generalization is unmeasured. The external grading formula is unknown. Peak process RSS in the report differs from total container memory consumption.

## Benchmark attribution

Big Buck Bunny footage is copyright 2008, Blender Foundation / www.bigbuckbunny.org, under CC BY 3.0. [License and source information](https://peach.blender.org/about/).

Sintel footage is copyright Blender Foundation / www.sintel.org, under CC BY 3.0. [License and source information](https://durian.blender.org/sharing/).

Downloaded videos and extracted frames remain in ignored benchmark data. The manifest records download URLs, source hashes, offsets, and attribution.
