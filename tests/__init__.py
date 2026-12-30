from contextlib import contextmanager
from pathlib import Path
from shutil import rmtree
from uuid import uuid4


@contextmanager
def temporary_workspace():
    from factorio_ia.config import DATA_DIR

    directory = DATA_DIR / f"test-{uuid4().hex}"
    directory.mkdir(parents=True)
    try:
        yield directory
    finally:
        rmtree(directory)
