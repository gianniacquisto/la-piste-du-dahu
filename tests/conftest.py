"""Shares the tests out over the processors, a whole area at a time: see "Checks" in ARCHITECTURE.md."""
import os
import pytest
from skigraph.fetch import DATA

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # every processor already runs tests of its own


def pytest_collection_modifyitems(items):
    """Tests that share a slow fixture go to one processor, so that it is made once. The largest areas go first, so that none is left for the end."""
    size = {}
    for item in items:
        shared = next((f for f in ("built", "every") if f in item.fixturenames), None)
        key = item.callspec.params.get(shared, "") if shared and hasattr(item, "callspec") else ""
        if shared:
            item.add_marker(pytest.mark.xdist_group(f"{item.path.stem}-{key}"))
        raw = DATA / "raw" / f"{key}.json"
        size[item] = raw.stat().st_size if key and raw.exists() else 0
    items.sort(key=lambda item: -size[item])
