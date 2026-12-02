from dataclasses import dataclass, asdict
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class Config:
    time_limit: float = 60.0
    memory_mib: int = 1024
    cpu_threads: int = 1
    max_dimension: int = 320
    thumbnail_dimension: int = 32
    neighbors: int = 4
    beam_width: int = 4
    seed_count: int = 8
    exhaustive_threshold: int = 12
    max_features: int = 160
    grid_size: int = 4
    lk_window: int = 21
    lk_levels: int = 3
    backtrack_error: float = 1.5
    smoothness_scale: float = 0.015
    reliable_confidence: float = 0.15
    displacement_weight: float = 0.02
    refinement_passes: int = 2
    reserve_seconds: float = 2.0


def load_config(path=None, overrides=None):
    values = asdict(Config())
    source = Path(path) if path else Path(__file__).resolve().parents[1] / 'config.json'
    if source.exists():
        values.update(json.loads(source.read_text(encoding='utf-8-sig')))
    elif path:
        raise ValueError(f'Configuration file does not exist: {source}')
    values.update({key: value for key, value in (overrides or {}).items() if value is not None})
    config = Config(**values)
    for key, value in asdict(config).items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f'{key} must be a finite number')
        if isinstance(getattr(Config(), key), int) and not isinstance(value, int):
            raise ValueError(f'{key} must be an integer')
        if value < 0 or (key not in {'time_limit', 'reserve_seconds', 'refinement_passes', 'lk_levels', 'displacement_weight', 'reliable_confidence', 'exhaustive_threshold'} and value == 0):
            raise ValueError(f'Invalid {key}: {value}')
    if config.reliable_confidence > 1:
        raise ValueError('reliable_confidence must be at most 1')
    return config
