# Execution ledger — .scratch/motion-ordering/plan.md

Base commit is 32859dd. Implementation branch is motion-ordering.

Ruling: Use a feature branch in the existing checkout. The approved design and user instructions are untracked in this checkout, so an additional worktree would require copying them and diverge from the shared workspace. No user files will be staged incidentally.

Ruling: Use a portable Markdown ledger instead of the Bash bookkeeping scripts on Windows. Their task extraction expects a different heading format from this approved plan. Record the same task status, verification, and deviations here.

Pre-flight: Tasks 1–4 share FrameStore, Config, Budget and MotionScorer. Equal-length fragmented comparisons require provisional complete scoring as specified. Task 5 consumes filename permutations and content IDs independently. Task 6 exercises the CLI and Docker contract. No interface conflict found.
