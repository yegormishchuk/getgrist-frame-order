# Execution ledger — .scratch/motion-ordering/plan.md

Base commit is 32859dd. Implementation branch is motion-ordering.

Ruling: Use a feature branch in the existing checkout. The approved design and user instructions are untracked in this checkout, so an additional worktree would require copying them and diverge from the shared workspace. No user files will be staged incidentally.

Ruling: Use a portable Markdown ledger instead of the Bash bookkeeping scripts on Windows. Their task extraction expects a different heading format from this approved plan. Record the same task status, verification, and deviations here.

Pre-flight: Tasks 1–4 share FrameStore, Config, Budget and MotionScorer. Equal-length fragmented comparisons require provisional complete scoring as specified. Task 5 consumes filename permutations and content IDs independently. Task 6 exercises the CLI and Docker contract. No interface conflict found.

Task 1: local checks complete, commit cb95527. Six runtime tests pass, including complete output at zero budget and image modes. Docker smoke testing was delayed by an unresponsive engine. User authorized restarting Docker Desktop, which restored the engine.

Task 2: complete, commit 88a4502. Five motion checks pass, including reversal, known translation, bounce, missing tracks, and pair reuse. Global and regional formulas are recorded in motion.py and will be described in NOTES.

Task 3: local checks complete. Five objective checks pass. Task 4 search tests pass after correcting a double-counted finalization reserve in seed-phase timing.

Ruling: Bound seed initialization to 25% of remaining compute time, search to 80% of time then remaining, leaving refinement a chance to run. The every-center iteration is cooperative and may be interrupted by the deadline. On interrupted runs some centers may remain unexplored.

Ruling: Use heap-based endpoint merging for the thumbnail fallback, reusing each pair comparison, rather than recomputing all fragment-pair distances after every merge. This preserves the selected endpoint heuristic and reduces fallback work.

Task 5: evaluator regression checks pass. Generated tuning/held-out synthetic inputs at 30, 100, and 300 frames. Existing video sources are separately split Blender animations, with attribution and provenance in the manifest. Live-action coverage remains a limitation.

Task 3: complete, checks included in a8bd553. Task 4: complete with search/refinement checks, including complete incumbent retention when interrupted.

Final review: fresh reviewer gpt-6.2-astra reviewed the implementation and plan. No critical issues. Seven important findings were reproduced with failing tests and fixed in one pass: lazy decoding, immediate complete-incumbent retention, empty-pair cache accounting, changed-triple refinement evaluation, unused-candidate recall, unique bounce turn/content-aware traces, and lossless bit-depth normalization for metrics.

Final: fixed missing fallback-join diagnostics. Regraded as important because the approved design requires observing thumbnail-based joins. Regression test failed at zero joins before the fix and passes with two observed joins.

Final: minor (deferred): The original occupied-neighbor unit test uses FakeStore instead of production FrameStore. Production behavior remains correct; the evaluator recall regression now additionally exercises candidate-set filtering.

Final: fixed effective-config/platform reporting as part of the important candidate-recall correction.

Final: Ruling: Final held-out quality and resource reports are executor-owned while the reviewer reads code. Replace intermediate reports with final-image measurements and identify peak RSS separately from the container memory cap. Cost if wrong is overstating validation.

Ruling: Use k=4 and beam width 4 after tuning-set comparisons matched k=8/width=8 quality with less work on straightforward clips. Keep smoothness scale 0.015 because 0.003 reduced bounce recovery. These are heuristic defaults; different data may favor other settings.

Ruling: Validate PNG headers and dimensions eagerly, decode pixels lazily within optional work. At an exhausted budget, a structurally plausible PNG may remain undecoded, so late pixel-stream corruption can go undetected. This is necessary to preserve complete fallback output without decoding the entire clip after the deadline.

Task 5: complete, evaluation tools in 3d70018. Full manifest has 48 reproducible source/count cases, with disjoint source splits. Final report measures nine held-out pan/foreground/Sintel cases; the separate edge report measures the corrected bounce and stop cases. Actual content IDs normalize 8-bit values losslessly to 16-bit, retaining 16-bit distinctions.

Task 6: complete. Final offline image passes 37/37 tests with --cpus 1 --memory 1g. Nine main held-out runs peak at 58.55 seconds wall time and 93.90 MiB process RSS. All 300-frame outputs are valid permutations. Pan and foreground recover fully, Sintel recovers 86.96% of adjacent pairs. Edge cases remain failures: bounce 27.59%, stop/repeat 44.83%. The true bounce triple never survived the beam, and stop/repeat quality deteriorated during refinement. These are disclosed limitations of the selected objective, with no specified quality floor.

Verification: reviewed fixes each had a failing regression before the fix. Whole local and container suites pass 37/37. Very short local budgets (0, 0.01, 3 seconds) still return 300 filenames. Docker builds successfully. No external publishing, merge, or push performed.

Review fixes are committed in 6460fd3. Final measurements use the corrected final image. The single remaining deferred minor is the original occupied-neighbor test's use of a test double.

Final tuning-only sensitivity check on the corrected 30-frame bounce/cut inputs: confidence 0.15 and 0.30 matched quality, and smoothness scale 0.003 reduced bounce recovery from 17.24% to 3.45% at a ten-second budget. Defaults remain unchanged. Summary saved in benchmarks/tuning-sensitivity.json.
