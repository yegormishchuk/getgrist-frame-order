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
        store = FrameStore(Path(args.directory), config, budget)
        result = thumbnail_order(store, budget)
        diagnostics = {'frames': len(result)}
        if len(result) >= 3 and budget.can_work(config.reserve_seconds):
            from frame_order.motion import MotionScorer
            from frame_order.search import reconstruct, refine
            scorer = MotionScorer(store, config, budget, trace=bool(args.diagnostics))
            diagnostics['thumbnail_order'] = [store.names[index] for index in result]
            result = reconstruct(store, scorer, config, budget, result)
            diagnostics['search_order'] = [store.names[index] for index in result]
            result = refine(result, scorer, store, config, budget)
            diagnostics['track_computations'] = scorer.track_computations
            diagnostics['thumbnail_fallback_joins'] = scorer.thumbnail_fallback_joins
            if scorer.retained_triples is not None:
                diagnostics['retained_triples'] = [[store.names[index] for index in triple] for triple in sorted(scorer.retained_triples)]
        if len(result) != len(store.names) or len(set(result)) != len(result):
            raise RuntimeError('Ordering is not a complete permutation')
        diagnostics['elapsed_seconds'] = monotonic() - started
        if sys.platform != 'win32':
            import resource
            diagnostics['peak_rss_mib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 if sys.platform != 'darwin' else 1024**2)
        if args.diagnostics:
            Path(args.diagnostics).write_text(json.dumps(diagnostics, indent=2), encoding='utf-8')
        print(json.dumps({key:value for key,value in diagnostics.items() if not key.endswith('_order') and key != 'retained_triples'}), file=sys.stderr)
        if result:
            sys.stdout.write('\n'.join(store.names[index] for index in result) + '\n')
        return 0
    except (ValueError, OSError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
