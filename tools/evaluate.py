"""Evaluate a predicted filename order against a known reference."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def validate_permutation(reference, prediction):
    if len(set(reference)) != len(reference) or Counter(reference) != Counter(prediction):
        raise ValueError('Prediction must contain every reference filename exactly once')


def adjacency_recovery(reference, prediction, content_ids):
    validate_permutation(reference, prediction)
    if len(reference) < 2:
        return None
    def pairs(order):
        content = [content_ids[item] for item in order]
        return Counter(tuple(sorted((a,b))) for a,b in zip(content, content[1:]))
    return sum((pairs(reference) & pairs(prediction)).values()) / (len(reference) - 1)


def full_match(reference, prediction, content_ids):
    validate_permutation(reference, prediction)
    expected = [content_ids[item] for item in reference]
    actual = [content_ids[item] for item in prediction]
    return actual == expected or actual == expected[::-1]


def content_id(path):
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ValueError(f'Cannot decode {path}')
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGRA)
    elif image.shape[2] == 3:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2BGRA)
    if image.dtype == np.uint8:
        image = image.astype(np.uint16) * 257
    digest = hashlib.sha256()
    digest.update(str((image.shape, str(image.dtype))).encode())
    digest.update(image.tobytes())
    return digest.hexdigest()


def validate_splits(entries):
    sources = {}
    for entry in entries:
        source, split = entry['source'], entry['split']
        if source in sources and sources[source] != split:
            raise ValueError(f'Source appears in multiple splits: {source}')
        sources[source] = split


def metrics(directory, reference, prediction):
    ids = {name: content_id(Path(directory) / name) for name in reference}
    return {'adjacency_recovery': adjacency_recovery(reference, prediction, ids), 'full_match': full_match(reference, prediction, ids)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('prediction', type=Path)
    args = parser.parse_args()
    print(json.dumps(metrics(args.directory, args.reference.read_text().splitlines(), args.prediction.read_text().splitlines()), indent=2))


if __name__ == '__main__':
    main()
