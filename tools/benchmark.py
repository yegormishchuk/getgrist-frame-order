"""Run reproducible CLI quality and runtime measurements."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
from dataclasses import asdict
import platform

from frame_order.config import load_config
from frame_order.frames import FrameStore
from tools.evaluate import metrics, validate_splits


def candidate_recall(store, true_order, k):
    all_ids = set(true_order)
    unused = set(true_order)
    continuation_hits, seed_hits = [], []
    for position, center in enumerate(true_order):
        unused.remove(center)
        if position+1 < len(true_order):
            continuation_hits.append(true_order[position+1] in store.nearest(center, unused, k))
        if 0 < position < len(true_order)-1:
            seed_neighbors = set(store.nearest(center, all_ids, k))
            seed_hits.append(true_order[position-1] in seed_neighbors and true_order[position+1] in seed_neighbors)
    return (sum(continuation_hits)/len(continuation_hits) if continuation_hits else None,
            sum(seed_hits)/len(seed_hits) if seed_hits else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=Path('benchmarks/data/manifest.json'))
    parser.add_argument('--output', type=Path, default=Path('benchmarks/results.json'))
    parser.add_argument('--split', choices=['tuning','heldout'])
    parser.add_argument('--counts', nargs='+', type=int)
    parser.add_argument('--kinds', nargs='+')
    parser.add_argument('--time-limit', type=float, default=60)
    parser.add_argument('--neighbors', type=int, default=4)
    parser.add_argument('--beam-width', type=int, default=4)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--docker', action='store_true')
    args = parser.parse_args()
    entries = json.loads(args.manifest.read_text())
    validate_splits(entries)
    output = []
    scratch = Path('.execution').resolve()
    scratch.mkdir(exist_ok=True)
    for entry in entries:
        if args.split and entry['split'] != args.split:
            continue
        if args.counts and entry['frames'] not in args.counts:
            continue
        if args.kinds and entry['kind'] not in args.kinds:
            continue
        directory = Path(entry['directory']).resolve()
        slug = directory.name
        diagnostic_path = scratch / (slug+'-diagnostics.json')
        if diagnostic_path.exists():
            diagnostic_path.unlink()
        options = ['--time-limit',str(args.time_limit),'--neighbors',str(args.neighbors),'--beam-width',str(args.beam_width)]
        if args.config:
            if args.docker:
                raise ValueError('Custom config benchmark currently supports local runs')
            options += ['--config', str(args.config)]
        if args.docker:
            command = ['docker','--context','desktop-linux','run','--rm','--network','none','--cpus','1','--memory','1g','-v',f'{directory}:/frames:ro','-v',f'{scratch}:/results','frame-order','/frames','--diagnostics',f'/results/{diagnostic_path.name}',*options]
        else:
            command = [sys.executable, 'order.py', str(directory),'--diagnostics',str(diagnostic_path),*options]
        started = time.monotonic()
        process = subprocess.run(command, capture_output=True, text=True, timeout=args.time_limit+60)
        wall = time.monotonic()-started
        if process.returncode:
            raise RuntimeError(f'{slug}: {process.stderr}')
        reference = Path(entry['reference']).read_text().splitlines()
        prediction = process.stdout.splitlines()
        diagnostic = json.loads(diagnostic_path.read_text())
        config = load_config(args.config, {'time_limit':args.time_limit, 'neighbors':args.neighbors,'beam_width':args.beam_width})
        row = {**entry, 'config': asdict(config), 'platform':'docker-linux-1cpu-1g' if args.docker else platform.platform(), 'wall_seconds':wall, 'process_seconds':diagnostic['elapsed_seconds'], 'peak_rss_mib':diagnostic.get('peak_rss_mib'), **metrics(directory,reference,prediction)}
        for stage in ('thumbnail_order','search_order'):
            if stage in diagnostic:
                row[stage] = metrics(directory,reference,diagnostic[stage])
        row['filename_baseline'] = metrics(directory,reference,sorted(reference))
        if 'retained_triples' in diagnostic:
            from tools.evaluate import content_id
            ids = {name:content_id(directory/name) for name in reference}
            def canonical_triple(triple):
                content = tuple(ids[name] for name in triple)
                return min(content, content[::-1])
            retained = {canonical_triple(triple) for triple in diagnostic['retained_triples']}
            true_triples = [canonical_triple(triple) for triple in zip(reference, reference[1:], reference[2:])]
            row['true_triples_ever_retained'] = sum(triple in retained for triple in true_triples) / len(true_triples) if true_triples else None
            if entry['kind'] == 'bounce':
                middle = len(reference)//2
                bounce = canonical_triple(reference[middle-1:middle+2])
                row['bounce_triple_ever_retained'] = bounce in retained
                final_triples = {canonical_triple(triple) for triple in zip(prediction,prediction[1:],prediction[2:])}
                row['bounce_triple_in_final'] = bounce in final_triples
        # Exact-neighbor recall is measured independently of the motion search.
        store = FrameStore(directory, config)
        index_by_name = {name:index for index,name in enumerate(store.names)}
        true_order = [index_by_name[name] for name in reference]
        row['thumbnail_next_recall'], row['thumbnail_both_neighbors_recall'] = candidate_recall(store, true_order, config.neighbors)
        output.append(row)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(output, indent=2), encoding='utf-8')
        print(f"{slug}: adjacency={row['adjacency_recovery']:.3f}, full={row['full_match']}, wall={wall:.2f}s, peak={row['peak_rss_mib']}", flush=True)


if __name__ == '__main__':
    main()
