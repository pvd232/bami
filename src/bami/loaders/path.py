from pathlib import Path


def load(path: Path) -> Path:
    if not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    return path