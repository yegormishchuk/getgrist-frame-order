# Motion-based Frame Ordering Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Reconstruct shuffled video frames using motion-based triple scoring within a configurable CPU runtime budget.

**Architecture:** Build a complete thumbnail ordering first, then improve it with cached sparse motion measurements, bidirectional beam search, fragment assembly, and bounded refinement. Evaluate every completed order using the same reversal-invariant objective. Preserve the complete incumbent across interrupted work.

**Tech Stack:** Python, NumPy, CPU OpenCV, standard-library unittest, Docker.

**Spec:** [Approved design](./spec.md). The repository stores specs and implementation work under `.scratch/<feature>/`.

## Global Constraints

- Runtime target is 60 seconds, 1 GiB of memory, and one CPU on 300-frame clips. Also measure 30- and 100-frame inputs. Feasibility remains to be measured.
- Tracking images have at most 320 pixels on the longer side, with aspect ratio preserved.
- Every input PNG filename appears exactly once on stdout. Diagnostics go to stderr. Empty inputs produce empty output.
- Runtime has no internet and no GPU. Install dependencies at image build time.
- All resource, tracking, scoring, and search settings are easy to change from one configuration file and command-line overrides.
- A sequence and its complete reversal are equivalent. Identical decoded images are interchangeable in local metrics, preserving multiplicity.
- Compare fragmented hypotheses through provisional joins, scoring all consecutive triples. An uncomputed score is never treated as zero.
- Tune on clips separated by source video from held-out evaluation clips.

## Review Focus

- Deadline during initialization or scoring preserves a complete permutation. Task 1 tests this with an injected clock and Task 6 measures process timing.
- Textureless images and duplicate images produce finite scores and deterministic complete output. Tasks 2 and 5 exercise these cases.
- Multiple fragments cannot improve their score by dropping cross-boundary triples. Task 3 checks equal-size hypotheses and completed orders.
- Occupied nearest neighbors cannot hide the next unused candidate. Task 3 checks shortlist refill explicitly.
- Different source resolutions and color modes preserve aspect ratio and correct image equivalence. Tasks 1 and 5 cover normalization.

## File responsibilities and shared types

- `order.py` owns CLI parsing, orchestration, validation, and output.
- `frame_order/config.py` and root `config.json` own the single set of defaults and overrides.
- `frame_order/frames.py` owns filename IDs, image normalization, bounded image access, thumbnails, and exact nearest-neighbor ranking.
- `frame_order/motion.py` owns feature detection, pair-track caching, triple measurements, confidence, and motion contribution.
- `frame_order/search.py` owns objective comparison, fragment joins, beam search, and refinement.
- `frame_order/budget.py` owns monotonic cooperative deadlines and bounded-cache accounting.
- `tools/evaluate.py` owns content-aware quality metrics and benchmark reports. `tools/make_synthetic.py` generates deterministic test clips and manifests.
- `tests/` contains the specific regression checks listed below. `tests/fixtures.py` owns small image generators and fake clocks used across tests.
- Modify `Dockerfile`, `README.md`, and `NOTES.md` for the final entry point and verified usage. Retain `order.js` as a forwarding launcher for existing `node order.js <dir>` callers. Keep `package.json` for that launcher.

Use sorted filename indices as frame IDs. Define `Order = tuple[int, ...]` and a `FrameStore` exposing `names`, `image(frame_id)`, `thumbnail(frame_id)`, and `nearest(frame_id, unused, k)`. `Config` holds validated settings. `Budget` exposes `can_work(reserve_seconds=0)` using an injectable monotonic clock. `MotionEvidence` exposes `smoothness`, `confidence`, `displacement`, and `contribution`.

An `Objective` has a motion sum including the calibrated small-displacement term, followed by a thumbnail-similarity tie-break. A fixed deterministic order key breaks exact ties. Canonicalize orders against their reversal before comparing keys. `evaluate_order(order, scorer, budget) -> Objective | None` returns `None` when interrupted. Never compare an incomplete objective with a completed one.

## Task 1 — Complete fallback and configurable runtime

**Files:** Create `order.py`, `config.json`, `frame_order/__init__.py`, `frame_order/config.py`, `frame_order/budget.py`, `frame_order/frames.py`, `tests/fixtures.py`, `tests/test_runtime.py`. Modify `Dockerfile` and `order.js`. Add a pinned runtime dependency file after verifying compatible package versions.

**Interfaces:** Produce `Config`, `Budget`, `FrameStore`, and `thumbnail_order(store, budget) -> Order`. The CLI accepts an optional input directory defaulting to `/frames`, `--config`, and overrides including `--time-limit`, `--memory-mib`, `--cpu-threads`, `--max-dimension`, and `--neighbors`.

- [x] Add regression tests named `test_empty_input`, `test_every_filename_once`, `test_one_and_two_frames`, `test_deadline_preserves_full_order`, `test_resize_preserves_aspect`, `test_cli_overrides`, and `test_invalid_image_fails`. Assert defaults of 60 seconds, 1024 MiB, one thread, and 320 pixels. Test grayscale and RGBA normalization, filenames with spaces, and ignored non-PNG entries.
- [x] Run `python -m unittest tests.test_runtime -v` and confirm the missing interfaces fail.
- [x] Implement the CLI, config validation, monotonic budget, and on-demand image loading. Initialize a full deterministic filename permutation before optional work. Produce a thumbnail-based ordering by joining singleton fragments at their closest endpoints. Check deadlines between bounded comparisons and retain a complete fallback if interrupted. Size-limit image caches and account for temporary decoded images separately.
- [x] Use at most 32 pixels on the long side for initial thumbnails, preserving aspect ratio on a shared canvas. Compare mean absolute RGB differences. Set explicit OpenCV and numerical-library thread limits. Keep all numerical defaults in configuration.
- [x] Switch Docker to Python with pinned CPU dependencies. Forward the existing Node launcher through Python, preserving its argument, stdout, stderr, and exit status. Verify both launchers on the digits fixture, checking output membership without claiming chronological accuracy.
- [x] Run the runtime tests and a Docker smoke test with `--network none`. Commit only the files belonging to this task after checks pass.

## Task 2 — Motion evidence and reusable pair tracks

**Files:** Create `frame_order/motion.py`, `tests/test_motion.py`. Extend `config.json` and synthetic fixture helpers.

**Interfaces:** Produce `MotionScorer(store, config, budget)`, `pair_tracks(center, other)`, and `score(a, b, c) -> MotionEvidence | None`. Cached points are always defined in the center frame. `None` means interrupted work.

- [x] Add `test_constant_translation_is_smooth`, `test_triple_reversal_is_equal`, `test_missing_tracks_has_zero_confidence`, `test_bounce_has_confident_poor_smoothness`, `test_track_reuse`, and `test_small_mover_on_textured_background`. Assert finite values in [0,1], `contribution == confidence * (2 * smoothness - 1)`, and fewer tracking calls when pairs are reused.
- [x] Run `python -m unittest tests.test_motion -v` and confirm failures before implementation.
- [x] Detect spatially distributed Shi–Tomasi corners in B and track them into A and C using pyramidal Lucas–Kanade. Track back to B and reject failed, out-of-image, or excessive-return-error tracks. Cache results by directed pair with a byte limit, including failed results.
- [x] For each common reliable point, define forward displacements as `v1 = pB - pA`, `v2 = pC - pB`. Compare `v2 - v1`. Start with an exponential squared-error mapping whose scale is configurable in normalized image coordinates. Confidence depends on reliable-track support, return errors, and occupied image regions. Use the same calculations for both directions.
- [x] Aggregate by a fixed spatial grid, weighting occupied regions rather than feature counts. Assess coherent background movement and residual local movement. Begin with robust median translation as the background estimate. Combine a regional average and a lower-quartile regional smoothness term so a small moving region contributes. Record exact formulas and initial scales in `spec.md` as builder-selected calibration choices before tuning.
- [x] Measure the symmetric displacement preference separately and apply its small configurable weight consistently in every objective comparison. Verify the tests, including camera pans and a moving foreground on a static textured background. Commit the task files.

## Task 3 — Consistent scoring, candidate selection, and fragment joins

**Files:** Create `frame_order/search.py`, `tests/test_objective.py`. Extend configuration.

**Interfaces:** Produce `canonical(order) -> Order`, `evaluate_order(order, scorer, budget) -> Objective | None`, `join_fragments(fragments, scorer, store, budget) -> Order | None`, and `starting_triples(store, scorer, unused, config, budget)` as an interruptible iterator.

- [x] Add `test_all_centers_considered`, `test_start_has_two_distinct_neighbors`, `test_shortlist_skips_used_frames`, `test_reverse_duplicate_merged`, `test_fragment_joins_include_all_triples`, `test_interrupted_objective_is_unavailable`, and `test_neutral_motion_uses_thumbnail_tie_break`. Use a fake scorer with explicit positive and negative contributions to make expected rankings exact.
- [x] Run `python -m unittest tests.test_objective -v` and confirm failures.
- [x] Implement exact thumbnail neighbor ranking for every middle frame. Begin with configurable `k = 8` and exhaustive candidates for at most 12 frames. Evaluate unordered candidate pairs. Keep k configurable and refill continuation lists from unused frames. Do not require mutual neighbors.
- [x] Implement fragment endpoint/orientation selection using fully computed adjacent motion triples when reliable. Use thumbnail distance when motion supplies no preference and filenames for deterministic ties. Provisional joins obey this same rule. Always score all m−2 triples in the provisional m-frame order.
- [x] Make tie-break sums symmetric, use stable accumulation order, and ensure fragmentation and construction history cannot change the objective for an identical resulting order. Bound or stream neighbor storage for larger inputs.
- [x] Verify the objective tests and commit the task files.

## Task 4 — Beam search, incumbent updates, and refinement

**Files:** Extend `frame_order/search.py`, `order.py`, `config.json`. Create `tests/test_search.py`.

**Interfaces:** Produce `reconstruct(store, scorer, config, budget, initial_order) -> Order` and `refine(order, scorer, store, config, budget) -> Order`. Both return a complete permutation.

- [x] Add `test_grows_from_middle_both_ends`, `test_beam_keeps_alternative_at_bounce`, `test_seed_fragment_after_tracking_loss`, `test_no_seed_uses_singletons`, `test_deadline_during_search_keeps_incumbent`, `test_refinement_repairs_internal_swap`, and `test_refinement_never_accepts_worse_objective` using fake scores and a fake clock.
- [x] Run `python -m unittest tests.test_search -v` and confirm failures.
- [x] Retain several motion-ranked starting triples. Start with eight seeds and beam width eight, configurable. Expand both ends, merge reversal duplicates, and compare equal-used-count states through provisional joins. When neither endpoint has a reliable candidate, close the current fragment and seed the unused remainder. Bound the number of retained states.
- [x] Check the incumbent's motion objective before comparing replacements. If it cannot be fully evaluated before the reserve, keep it. Fully assemble and score promising hypotheses before replacing the incumbent. Report seed progress, fallback joins, and bounce-survival diagnostics on stderr or an explicit diagnostics file.
- [x] Try bounded single-frame relocations and segment reversals. Recompute affected triple contributions and endpoint tie-break terms. Start with at most two refinement passes. Accept only complete, strictly improved objectives. Reserve an initial two seconds for finalization, configurable and subject to timing measurements.
- [x] Verify search tests and the complete regression suite. Commit the task files.

## Task 5 — Content-aware evaluation and tuning data

**Files:** Create `tools/evaluate.py`, `tools/make_synthetic.py`, `tests/test_evaluate.py`, and `benchmarks/manifest.json`.

**Interfaces:** Produce `adjacency_recovery(reference, prediction, content_ids) -> float | None` and `full_match(reference, prediction, content_ids) -> bool`. Manifest entries identify source video, split, frame directory, original-order file, provenance, and generation parameters. Define a CLI that emits JSON reports.

- [x] Add `test_reversal_is_correct`, `test_duplicate_content_preserves_counts`, `test_invalid_filename_permutation_rejected`, `test_empty_and_single_frame_metric`, and `test_split_has_disjoint_sources`. For reference `[a,b,b,c]` and prediction `[a,b,c,b]`, assert adjacency recovery is `2/3`, preventing duplicate-edge overcounting. For fewer than two frames report adjacency as unavailable and validate full-match separately.
- [x] Run `python -m unittest tests.test_evaluate -v` and confirm failures.
- [x] Decode into a consistent full-resolution pixel representation for content IDs. Compute multiset intersections of unordered content-adjacency pairs. Validate filename permutations before quality metrics. Report whole-order match against both reference directions.
- [x] Generate deterministic pans, foreground motion, bounces, stops, exact repeats, shot cuts, skipped frames, and variable-speed clips at 30, 100, and 300 frames. Maintain tuning and held-out generator seeds/scenes. Acquire a small set of licensed real clips from documented sources, preserving attribution and splitting by source video. Avoid placing large videos in git.
- [x] Measure shortlist recall for true continuations and both true seed neighbors, beam survival near the bounce, and quality before and after refinement. Benchmark against filename ordering, thumbnail-only ordering, and exhaustive small-clip motion candidates.
- [x] Tune k, beam width, confidence thresholds, and smoothness scales only on tuning sources. Save selected defaults and results. Run the held-out report after freezing defaults. Verify evaluator tests and commit the task files and manifests.

## Task 6 — Resource validation and delivery

**Files:** Modify `Dockerfile`, `README.md`, `NOTES.md`, and configuration defaults as supported by measurements. Add benchmark results under `benchmarks/results.json` with provenance and settings.

- [x] Run `python -m unittest discover -s tests -v` and confirm all regression tests pass.
- [x] Build the image and run each benchmark under `--network none --cpus 1 --memory 1g`, with the input mounted read-only. Measure startup-to-output elapsed time, peak container memory, output validity, and quality. Include full-resolution sources to expose decoding peaks.
- [x] Inject very small time budgets and force expiry during fallback, tracking, beam expansion, and refinement. Verify complete deterministic output for valid inputs, allowing documented process-startup/finalization overhead. Measure maximum uninterruptible operation duration. Reduce work batches or adjust reserve when overshoot occurs.
- [x] Confirm the selected 300-frame benchmark meets the target or reduce search settings and remeasure the affected cases. If the target remains unmet, record the measured limitation explicitly instead of marking the resource requirement achieved. Confirm configuration overrides change behavior without code edits.
- [x] Replace the starter NOTES with actual experiments, held-out quality, timings, parameter choices, and remaining failures. Document the Node forwarding launcher's Python dependency, Python/Docker usage, configuration, and diagnostics. State reverse-direction ambiguity and chronology limits across unrelated shots.
- [x] Review the diff for unrelated changes. Keep pre-existing `.agents`, `AGENTS.md`, and other user files outside task commits. Commit only the implementation and its supporting documents after the checks pass.

## Plan self-review

Coverage includes the approved input contract, complete fallback, motion confidence, global/local evidence, every-center seed selection, unused-neighbor refill, reversal handling, fragment scoring, refinement, composite-score extension point, content-aware metrics, held-out evaluation, and resource targets. Shared interfaces above are the contract between tasks. New tests target specific ordering, interruption, or metric regressions. Runtime and quality claims require the measurements in Tasks 5 and 6.
