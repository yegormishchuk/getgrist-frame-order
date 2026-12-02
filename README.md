# Frame order

Someone has shuffled the frames of every video in our archive. Put them back in order.

## Running this solution

```sh
docker build -t frame-order .
docker run --rm --network none --cpus 1 --memory 1g -v /path/to/video:/frames:ro frame-order
```

The image prints each PNG filename exactly once. A compact execution summary goes to stderr. The default runtime target is 60 seconds for 300 frames. Configuration lives in `config.json`. Command-line values override the configuration.

```sh
docker run --rm --network none --cpus 1 --memory 1g -v /path/to/video:/frames:ro frame-order /frames --time-limit 30 --neighbors 8 --beam-width 8 --max-dimension 240
```

`--memory-mib` controls internal cache sizing and `--cpu-threads` controls library threads. Set Docker's memory and CPU flags as well to enforce container limits. The time budget is cooperative, with time reserved for output. Decoding and individual tracking calls can overrun a very small requested budget.

For local Python use, install Python 3.12 and the pinned dependencies in a virtual environment.

```sh
python -m venv .venv
# Activate the virtual environment using your shell's activation command.
python -m pip install -r requirements.txt
python order.py examples/digits
python -m unittest discover -s tests -v
```

`node order.js <directory>` forwards to Python. It finds the project's `.venv` interpreter automatically, or uses `PYTHON` when set, then `python` from PATH. The Docker entry point uses Python directly.

For full stage orderings and tracking counts, pass `--diagnostics /writable/path/run.json`. The output directory must already exist. All algorithm settings can also be supplied in a JSON file through `--config`.

## Reproducing evaluation

```sh
python -m tools.make_synthetic
python -m tools.prepare_video
python -m tools.benchmark --docker --split tuning --counts 30 100 300 --output benchmarks/tuning-results.json
python -m tools.benchmark --docker --split heldout --counts 30 100 300 --output benchmarks/heldout-results.json
```

The video preparation command requires `curl` on the host and downloads benchmark data into ignored `benchmarks/data/`. Runtime containers remain offline. The benchmark driver currently selects the Docker Desktop `desktop-linux` context. For other Docker installations, change that context in `tools/benchmark.py` or run the Python CLI and evaluator directly.

Tune on the tuning split, then evaluate on held-out sources. Reports include unordered adjacency recovery, complete-order match in either direction, thumbnail and search stage quality, candidate recall, process runtime, and Linux peak process RSS. RSS excludes some container overhead. Container limits provide the memory cap during these runs. See `NOTES.md` for experiments and limitations.

## Input

A video is a directory of PNG frames. The names are random. All frames in a video are
the same size. There is no audio.

`examples/digits/` is a tiny video of five frames showing the numbers 1 to 5, shuffled.
We score your solution on real videos.

## What to write

A git repo with a `Dockerfile` at the root. We build it once, then run it on each video:

```
docker build -t frame-order .
docker run --rm --network none -v /path/to/video/:/frames:ro frame-order
```

Your program prints the names of the frames to standard output, one per line, in your
best guess at their original order. Every frame appears exactly once.

## Rules

Don't expect internet access or a GPU when your program is running.

Use whatever tools you like, AI assistants included.

## Submitting

1. Click "Use this template" to make a private copy. Don't fork it.
2. Add your solution, and a short `NOTES.md` on what you tried and where it still goes
   wrong.
3. Add [@grist-hiring](https://github.com/grist-hiring) as a collaborator (Settings >
   Collaborators).
4. Fill in [this form](https://hiring.getgrist.com/forms/46sui68xMKyENn1AT4H6SY/7) with your
   repo URL and your resume. If you prefer, put your resume in the repo instead, as
   `RESUME.md` or `RESUME.pdf` at the top level.

Submissions must be in a private repo to be reviewed.
