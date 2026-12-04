#!/usr/bin/env python3
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from social_hub.server import serve  # noqa: E402


if __name__ == "__main__":
    serve()
