"""How roster size changes the supply of each task kind. No model involved."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from ripple.tasks import tasks_from_seed  # noqa: E402
from ripple.world import SIZES  # noqa: E402

if __name__ == "__main__":
    with ProcessPoolExecutor(8) as ex:
        for size in SIZES:
            ts = [t for x in ex.map(partial(tasks_from_seed, size=size), range(90_000, 91_500), chunksize=16) for t in x]
            print(size, dict(Counter(t.kind for t in ts if t.meta["stale_matters"])),
                  "min changes", dict(sorted(Counter(t.min_changes for t in ts if t.min_changes).items())))
