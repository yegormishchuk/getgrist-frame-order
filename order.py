"""Print a complete frame ordering, with optional motion-based improvement."""
import argparse
import json
import os
from pathlib import Path
import sys
from time import monotonic


def main():
    started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', default='/frames')
    parser.add_argument('--config')
    parser.add_argument('--diagnostics')
    for option in ('time-limit', 'reserve-seconds'):
        parser.add_argument('--' + option, type=float)
    for option in ('memory-mib', 'cpu-threads', 'max-dimension', 'neighbors', 'beam-width', 'seed-count', 'exhaustive-threshold', 'refinement-passes'):
        parser.add_argument('--' + option, type=int)
    args = parser.parse_args()
    try:
        from frame_order.config import load_config
        overrides = vars(args).copy()
        for key in ('directory', 'config', 'diagnostics'):
            overrides.pop(key)
        config = load_config(args.config, overrides)
        for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[variable] = str(config.cpu_threads)
        import cv2
        cv2.setNumThreads(config.cpu_threads)
        from frame_order.budget import Budget
        from frame_order.frames import FrameStore, thumbnail_order
        budget = Budget(config.time_limit, started=started)
        store = FrameStore(Path(args.directory), config)
        result = thumbnail_order(store, budget)
        diagnostics = {'frames': len(result)}
        # Motion integration is added with the search stage.
        if len(result) != len(store.names) or len(set(result)) != len(result):
            raise RuntimeError('Ordering is not a complete permutation')
        diagnostics['elapsed_seconds'] = monotonic() - started
        if args.diagnostics:
            Path(args.diagnostics).write_text(json.dumps(diagnostics, indent=2), encoding='utf-8')
        print(json.dumps(diagnostics), file=sys.stderr)
        if result:
            sys.stdout.write('\n'.join(store.names[index] for index in result) + '\n')
        return 0
    except (ValueError, OSError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
