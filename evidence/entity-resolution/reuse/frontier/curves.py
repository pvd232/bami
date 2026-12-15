"""Measure a fixed full session across widths in counterbalanced order."""

import os

from breadth import main

for width in (
    1,
    2,
    4,
    8,
    16,
    32,
    32,
    16,
    8,
    4,
    2,
    1,
    8,
    4,
    16,
    2,
    32,
    1,
    1,
    32,
    2,
    16,
    4,
    8,
):
    os.environ["GROUP_SIZE"] = str(width)
    main("portable_cosine")
