"""Run a disposable plan with an explicit checker identity for each build."""

import os
from pathlib import Path

import breadth
from viper.references import FileIdentity

binary = Path(os.environ["CANDIDATE"])
pin = FileIdentity.from_bytes(binary.read_bytes())
breadth.BINARY = binary
breadth.checker_pin = lambda: pin
breadth.main("portable_cosine")
