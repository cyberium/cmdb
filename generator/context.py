"""What every table builder receives: sources, output, rule counter, key sets, id remaps, flags."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .flagmap import Flags
from .keys import KeySets
from .normalize import Normalizer
from .reader import EXPS, Sources
from .remap import IdRemap
from .rules import RuleCounter
from .writer import Writer


class Context:
    def __init__(self, out_path: Path, ddl: Path) -> None:
        self.rule = RuleCounter()
        self.src = Sources(self.rule)              # stage 1: read-only sources (D30 on FLOAT columns)
        self.out = Writer(out_path, ddl)           # stage 4: the new database, from the DDL
        self.keys = KeySets(self.src)              # existence keys per expansion
        self.norm = Normalizer(self.src, self.keys, self.rule)
        self.ids = IdRemap(self)                   # conditions, equipment, personal lists
        self.norm.ids = self.ids
        self.flags = Flags(self.src, self.rule)    # semantic flags (registry bridge)
        # creature -> vendor / trainer list links: found by creatures.py, written by vendors.py
        self.list_links: dict[str, dict[str, list]] = defaultdict(lambda: {e: [] for e in EXPS})
