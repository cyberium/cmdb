"""D33 (1): the meaning of every kept column across expansions — blocking check.

    python3 -I tools/meaning_check.py            # check; exit 1 on failure, last line = summary
    python3 -I tools/meaning_check.py -v         # also every alert and how it is resolved
    python3 -I tools/meaning_check.py --column item_template.BagFamily   # one column in detail
    python3 -I tools/meaning_check.py --no-cache # recompute the detectors (cache: out/meaning-cache.json)
    python3 -I tools/meaning_check.py --markdown # tables of the meaning report (Markdown)

Every column kept by cmdb (statuses `kept` / `flag` of generator/data/column-coverage.tsv) must have a
status in schema/meaning.py (same, revised, converted, per_expansion_id, ref, key, text, single, problem). Two
families of detectors raise alerts, and every alert must be resolved by that status:

* C++ (tools/cpp_columns.py): how each core reads the column — type read (SQLStorage format char or
  Field getter), enumerators it is compared / switched / cast to (same name with another value, same value
  under another name, enum of another type), DBC / SQL stores it indexes, constant factors applied, unit
  hints of the member declaration, column read by some cores only.
* Data, on the entities present in several expansions (rows aligned on the source primary key or the
  alignment of schema/meaning.py), per pair of expansions:
    map    an integer value of v almost always becomes another value in w (bag_family 8 -> 128);
    bits   a bit of v is not kept in w, moved to another bit or vanished (npc_flags 0x4 -> 0x80);
    scale  w / v about constant and not 1 (autoCloseTime 1/65536 s -> ms: x 0.015259).
  Columns converted by the flag registry are checked again on their semantic values, and columns with a
  `convert` function (rules of the generator re-implemented independently) on their converted values.

Resolution: `same` accepts no data alert at all and a C++ alert only with an explicit `ack` (heuristic noise);
`revised` (same meaning, data rewritten in bulk between expansions) accepts data alerts explained by its proof;
`converted` accepts the alerts of the raw values, but its converted values must be silent (or acked);
`per_expansion_id` accepts both (they are its evidence); `ref` accepts data alerts (the target is versioned by
its own key, D24); `key` / `text` / `single` are not compared by the data detectors; `problem` (a meaning
difference the generator copies raw) always fails, with its fix, until the generator converts the column.
Also checked: the known cases of schema/meaning.CALIBRATION are still detected, and meta_go_type_field of
out/cmdb.sqlite (the meaning cmdb declares for each gameobject data slot) agrees with the cores' layout.
This check imports neither the generator nor its rules (D33: a control does not import what it controls);
it reads out/rules.tsv to verify that a cited rule was applied.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import inspect
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import sources as src  # noqa: E402
from schema import meaning as M  # noqa: E402

TSV = ROOT / "generator/data/column-coverage.tsv"
CACHE = ROOT / "out/meaning-cache.json"
RULES_TSV = ROOT / "out/rules.tsv"
EXPS = "vtw"
PAIRS = (("v", "t"), ("v", "w"), ("t", "w"))
DATA_KINDS = ("map", "bits", "scale")

# Calibration: every known case is found with margin, noise kept low.
MAP_MIN, MAP_SHARE, MAP_MAX_DISTINCT = 10, 0.9, 512
BIT_MIN, BIT_KEEP, BIT_MOVE = 5, 0.5, 0.8
SCALE_MIN, SCALE_DIFF_SHARE, SCALE_TIGHT, SCALE_SHARE, SCALE_UNIT = 10, 0.5, 0.02, 0.8, 0.02


# ------------------------------------------------------------------ inventory

def kept_columns() -> dict[tuple[str, str], dict]:
    out = {}
    with open(TSV, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["status"] in ("kept", "flag"):
                out[(r["source_table"], r["source_column"])] = {
                    "presence": r["presence_vtw"].replace("-", ""), "status": r["status"], "target": r["target_or_reason"]}
    return out


# ------------------------------------------------------------------ data detectors

def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def detect_map(pairs: list[tuple]) -> list[tuple]:
    """(x, y, k, n): value x of the first expansion becomes y != x in k of its n occurrences."""
    by = defaultdict(Counter)
    for x, y in pairs:
        if x and y:
            by[x][y] += 1
    if len(by) > MAP_MAX_DISTINCT:
        return []
    out = []
    for x, c in by.items():
        n = sum(c.values())
        if n < MAP_MIN:
            continue
        y, k = c.most_common(1)[0]
        if y != x and k / n >= MAP_SHARE:
            out.append((x, y, k, n))
    return sorted(out, key=lambda s: -s[3])


def _u(v: int) -> int:
    return v & 0xFFFFFFFFFFFFFFFF if v < 0 else v


def detect_bits(pairs: list[tuple]) -> list[tuple]:
    """(i, j or None, n, keep): bit i of the first expansion kept in only `keep` of its n rows, moved to bit j."""
    xs = [(_u(int(x)), _u(int(y))) for x, y in pairs if x is not None and y is not None]
    if not xs:
        return []
    allx = 0
    for x, _ in xs:
        allx |= x
    out = []
    for i in range(64):
        b = 1 << i
        if not allx & b:
            continue
        sel = [(x, y) for x, y in xs if x & b]
        n = len(sel)
        if n < BIT_MIN:
            continue
        keep = sum(1 for _, y in sel if y & b) / n
        if keep >= BIT_KEEP:
            continue
        best = None
        ys = 0
        for _, y in sel:
            ys |= y
        for j in range(64):
            bj = 1 << j
            if j == i or not ys & bj:
                continue
            m = sum(1 for x, y in sel if (y & bj) and not (x & bj)) / n
            if m >= BIT_MOVE and (best is None or m > best[1]):
                best = (j, m)
        out.append((i, best[0] if best else None, n, round(keep, 2)))
    return out


def detect_scale(pairs: list[tuple]) -> tuple | None:
    """(ratio, differing, compared, share): y / x about constant over the differing non-zero pairs."""
    nz = [(x, y) for x, y in pairs if x and y]
    if len(nz) < SCALE_MIN:
        return None
    d = [(x, y) for x, y in nz if x != y]
    if len(d) < SCALE_MIN or len(d) / len(nz) < SCALE_DIFF_SHARE:
        return None
    rs = sorted(y / x for x, y in d)
    m = rs[len(rs) // 2]
    if abs(m - 1) <= SCALE_UNIT:
        return None
    within = sum(1 for r in rs if abs(r - m) <= SCALE_TIGHT * abs(m)) / len(rs)
    if within < SCALE_SHARE:
        return None
    return (round(m, 6), len(d), len(nz), round(within, 2))


def run_detectors(pairs: list[tuple], bits: bool, is_float: bool) -> list[tuple[str, str]]:
    out = []
    if bits and not is_float:
        b = detect_bits(pairs)
        if b:
            out.append(("bits", "; ".join(f"bit {i}" + (f"->{j}" if j is not None else " vanished") + f" (n={n} kept {k})"
                                          for i, j, n, k in b[:6]) + (f" (+{len(b) - 6})" if len(b) > 6 else "")))
    if not is_float and not bits:
        m = detect_map(pairs)
        if m:
            out.append(("map", ", ".join(f"{x}->{y} ({k}/{n})" for x, y, k, n in m[:5]) + (f" (+{len(m) - 5})" if len(m) > 5 else "")))
    s = detect_scale(pairs)
    if s:
        out.append(("scale", f"x{s[0]} on {s[1]}/{s[2]} pairs ({s[3]} within {SCALE_TIGHT:.0%})"))
    return out


class Data:
    """Rows of every kept source table, aligned across expansions."""

    def __init__(self) -> None:
        self.conn = {e: src.connect(e) for e in EXPS}
        self._tn = {}

    def table_name(self, e: str, t: str) -> str | None:
        k = (e, t)
        if k not in self._tn:
            self._tn[k] = t if src.columns(self.conn[e], t) else ("spell." + t if src.columns(self.conn[e], "spell." + t) else None)
        return self._tn[k]

    def meta(self, e: str, t: str, sql: str):
        tn = self.table_name(e, t)
        if not tn:
            return None
        schema, tbl = src.split_table(tn)
        return self.conn[e].execute(sql.replace("{s}", f'"{schema}"'), (tbl,)).fetchall()

    def key(self, t: str) -> tuple[str, ...] | None:
        if t in M.ALIGN:
            return tuple(M.ALIGN[t])
        for e in "wtv":
            r = self.meta(e, t, "SELECT primary_key FROM {s}._mysql_tables WHERE table_name = ?")
            if r and r[0][0]:
                return tuple(r[0][0].split(","))
        return None

    def float_cols(self, e: str, t: str) -> set[str]:
        r = self.meta(e, t, "SELECT column_name FROM {s}._mysql_columns WHERE table_name = ? AND "
                            "(column_type LIKE 'float%' OR column_type LIKE 'double%' OR column_type LIKE 'decimal%')")
        return {x[0] for x in r or ()}

    def load(self, e: str, t: str, key: tuple, cols: list[str]) -> dict | None:
        tn = self.table_name(e, t)
        if not tn:
            return None
        have = set(src.columns(self.conn[e], tn))
        if any(k not in have for k in key):
            return None
        cs = [c for c in dict.fromkeys(cols) if c in have and c not in key]
        schema, tbl = src.split_table(tn)
        sel = ", ".join(f'"{c}"' for c in list(key) + cs)
        out = {}
        nk = len(key)
        for row in self.conn[e].execute(f'SELECT {sel} FROM "{schema}"."{tbl}"'):
            k = row[:nk]
            if k not in out:
                out[k] = dict(zip(cs, row[nk:]))
        return out


def _pairs(A: dict, B: dict, ca: str, cb: str, match=(), when=None, sl=None):
    """{slice: [(x, y)]} on the common keys of two expansions."""
    groups = defaultdict(list)
    for k in A.keys() & B.keys():
        ra, rb = A[k], B[k]
        if ca not in ra or cb not in rb:
            return {}
        if any(ra.get(m) != rb.get(m) for m in match):
            continue
        if when and not (when[1](ra.get(when[0])) and when[1](rb.get(when[0]))):
            continue
        x, y = ra[ca], rb[cb]
        if x is None or y is None or not _num(x) or not _num(y):
            continue
        g = ""
        if sl:
            if ra.get(sl) != rb.get(sl):
                continue
            g = f"{sl}={ra.get(sl)}"
        groups[g].append((x, y))
    return groups


def data_alerts(kept: dict, data: Data) -> dict[str, list]:
    """'table.column' -> [(kind, pair, slice, detail)] on raw values, converted values and semantic flag values."""
    out = defaultdict(list)
    bytab = defaultdict(list)
    for (t, c), info in kept.items():
        bytab[t].append(c)
    for t, cols in sorted(bytab.items()):
        key = data.key(t)
        if not key:
            continue
        match = tuple(M.MATCH.get(t, ()))
        sl = M.SLICE.get(t)
        whens = {c: w for (tt, c), w in M.WHEN.items() if tt == t}
        extra = list(match) + ([sl[0]] if sl else []) + [w[0] for w in whens.values()]
        cross = [(a, b) for (tt, a, b) in M.CROSS if tt == t]
        rows = {e: data.load(e, t, key, cols + extra) for e in EXPS}
        rows = {e: r for e, r in rows.items() if r is not None}
        floats = set().union(*(data.float_cols(e, t) for e in rows)) if rows else set()
        conv = {c: f for (tt, c), f in M.CONVERT.items() if tt == t}
        todo = [(c, c, c) for c in cols if c not in key and kept[(t, c)]["presence"]]
        todo += [(a, a, b) for a, b in cross]
        for name, ca, cb in todo:
            info = kept[(t, name)]
            bits = info["status"] == "flag" or (t, name) in M.BITS or any(w in name.lower() for w in ("flag", "mask"))
            for a, b in PAIRS:
                if a not in rows or b not in rows:
                    continue
                groups = _pairs(rows[a], rows[b], ca, cb, match, whens.get(name),
                                sl[0] if sl and name in sl[1] else None)
                for g, prs in groups.items():
                    for kind, d in run_detectors(prs, bits, ca in floats or cb in floats):
                        out[f"{t}.{name}"].append((kind, a + b, g, d))
                    if name in conv:
                        f = conv[name]
                        cp = [(f(x, a, g), f(y, b, g)) for x, y in prs]
                        for kind, d in run_detectors(cp, bits, True if isinstance(cp[0][0], float) else False):
                            out[f"{t}.{name}"].append(("converted." + kind, a + b, g, d))
    return dict(out)


def semantic_alerts(data: Data) -> dict[str, list]:
    """Bits detector on the semantic values of every flag registry domain (alerts on its legacy columns)."""
    from collections import Counter as _C

    from schema import flags as F
    out = defaultdict(list)
    for d in F.DOMAIN_LIST:
        fields = {e: d.fields[e] for e in EXPS if e in d.fields}
        if len(fields) < 2:
            continue
        tables = {f.table.split(".")[-1] for e in fields for f in fields[e].values()}
        if len(tables) != 1:
            continue
        t = tables.pop()
        key = data.key(t)
        if not key:
            continue
        match = tuple(M.MATCH.get(t, ()))
        sem = {}
        cache = {}
        for e, fl in fields.items():
            rows = data.load(e, t, key, list(fl) + list(match))
            if rows is None:
                continue
            vals = {}
            for k, r in rows.items():
                legacy = tuple((c, r.get(c)) for c in fl)
                ck = (e, legacy)
                if ck not in cache:
                    try:
                        cache[ck] = d.to_semantic(e, dict(legacy), _C())
                    except Exception:      # noqa: BLE001 - a refused value is the registry's business (tests)
                        cache[ck] = None
                vals[k] = (cache[ck], tuple(r.get(m) for m in match))
            sem[e] = vals
        names = sorted({f"{t}.{c}" for fl in fields.values() for c in fl})
        for a, b in PAIRS:
            if a not in sem or b not in sem:
                continue
            prs = [(sem[a][k][0], sem[b][k][0]) for k in sem[a].keys() & sem[b].keys()
                   if sem[a][k][1] == sem[b][k][1] and sem[a][k][0] is not None and sem[b][k][0] is not None]
            for kind, det in run_detectors(prs, True, False):
                for n in names:
                    out[n].append(("semantic." + kind, a + b, d.name, det))
    return out


# ------------------------------------------------------------------ C++ detector

def cpp_alerts(kept: dict) -> tuple[dict[str, list], dict[str, str], Counter]:
    """('table.column' -> [(kind, detail)], 'table.column' -> how it is read, counters)."""
    import cpp_columns as C
    out, how, stats = {}, {}, Counter()
    for (t, c), info in sorted(kept.items()):
        pres = info["presence"]
        sigs = {e: C.signature(e, t, c, tuple(M.ENUM_OF.get((t, c), ()))) for e in pres}
        read = {e: s for e, s in sigs.items() if s}
        if not read:
            stats["not found"] += 1
            how[f"{t}.{c}"] = "-"
            out[f"{t}.{c}"] = [("unknown", f"reader not found in the cores of {pres} (no SQLStorage slot, no SELECT "
                                           "literal + fields[i]): the C++ part of the proof is manual")]
            continue
        stats["read"] += 1
        al = C.compare(sigs, pres)
        if t == "gameobject_template" and c.startswith("data") and c[4:].isdigit():
            al += C.go_layout_alerts(int(c[4:]))
        if al:
            out[f"{t}.{c}"] = al
        how[f"{t}.{c}"] = " ".join(f"{e}:{'/'.join(sorted(s.kinds))}" for e, s in read.items())
    for t in sorted({t for t, _ in kept}):
        for e in EXPS:
            mm = C.format_mismatch(e, t)
            if mm:
                stats[f"format mismatch {e}.{t}: {mm}"] += 1
    return out, how, stats


# ------------------------------------------------------------------ cache

def _fingerprint() -> str:
    h = hashlib.sha256()
    for p in (ROOT / "tools/meaning_check.py", ROOT / "tools/cpp_columns.py", src.SOURCES_DIR / "manifest.json"):
        h.update(p.read_bytes() if p.exists() else b"-")
    for p in sorted((ROOT / "schema/flags").glob("*.py")):
        h.update(p.read_bytes())
    h.update(repr((M.ALIGN, M.MATCH, M.SLICE, sorted(M.CROSS), sorted(M.BITS), sorted(M.ENUM_OF.items()))).encode())
    for k, w in sorted(M.WHEN.items()):
        h.update(repr(k).encode() + inspect.getsource(w[1]).encode())
    for k, f in sorted(M.CONVERT.items()):
        h.update(repr(k).encode() + inspect.getsource(f).encode())
    for e in EXPS:          # the three cores: file sizes and mtimes
        root = src.CORE_SRC[e].parent
        st = [(p.as_posix(), p.stat().st_size, int(p.stat().st_mtime)) for p in sorted(root.rglob("*.[ch]*"))]
        h.update(repr(st).encode())
    return h.hexdigest()


def _timed(fn, *args):
    t0 = time.time()
    return fn(*args), time.time() - t0


def _data_part(kept: dict) -> dict:
    return data_alerts(kept, Data())


def _semantic_part() -> dict:
    return semantic_alerts(Data())


def detect(kept: dict, use_cache: bool) -> dict:
    """Run the detectors (C++, data per table group, semantic flags) in parallel processes, or read the cache."""
    from concurrent.futures import ProcessPoolExecutor
    fp = _fingerprint()
    if use_cache and CACHE.exists():
        c = json.loads(CACHE.read_text())
        if c.get("fingerprint") == fp:
            return c
    tables = sorted({t for t, _ in kept}, key=lambda t: -sum(1 for x in kept if x[0] == t))
    groups = [tables[i::8] for i in range(8)]
    with ProcessPoolExecutor(max_workers=17) as ex:
        f_cpp = [ex.submit(_timed, cpp_alerts, {k: v for k, v in kept.items() if k[0] in g}) for g in groups]
        f_sem = ex.submit(_timed, _semantic_part)
        f_data = [ex.submit(_timed, _data_part, {k: v for k, v in kept.items() if k[0] in g}) for g in groups]
        cpp, how, stats, t_cpp = {}, {}, Counter(), 0.0
        for f in f_cpp:
            (c, h, st), sec = f.result()
            cpp.update(c)
            how.update(h)
            stats.update(st)
            t_cpp = max(t_cpp, sec)
        data = defaultdict(list)
        t_data = 0.0
        for f in f_data + [f_sem]:
            part, sec = f.result()
            t_data = max(t_data, sec)
            for k, v in part.items():
                data[k] += v
    res = {"fingerprint": fp, "cpp": cpp, "how": how, "cpp_stats": dict(stats), "data": dict(data),
           "seconds": {"cpp": round(t_cpp, 1), "data": round(t_data, 1)}}
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(res, indent=0, default=list))
    return res


# ------------------------------------------------------------------ resolution

def applied_rules() -> set[str] | None:
    if not RULES_TSV.exists():
        return None
    with open(RULES_TSV, encoding="utf-8") as fh:
        return {r["rule"] for r in csv.DictReader(fh, delimiter="\t") if int(r["count"] or 0) > 0}


def resolve(kept: dict, det: dict) -> tuple[list, list, Counter]:
    """(problems, resolved alerts [(column, source, kind, detail, resolution)], counters)."""
    problems, resolved = [], []
    counts = Counter()
    rules = applied_rules()
    from schema import flags as F
    for (t, c) in sorted(kept):
        name = f"{t}.{c}"
        m = M.COLUMNS.get((t, c))
        if m is None:
            problems.append((name, "no status"))
            continue
        counts[m.status] += 1
        if m.status not in M.STATUSES:
            problems.append((name, f"unknown status {m.status}"))
            continue
        if not m.proof:
            problems.append((name, "status without proof"))
        if m.status == "problem":
            problems.append((name, f"KNOWN ERROR (meaning differs, value copied raw): {m.proof} | fix: {m.fix}"))
        if m.status == "converted":
            for ref in m.refs:
                if ref.startswith("registry:"):
                    dom = ref.split(":", 1)[1]
                    d = F.REGISTRY.get(dom)
                    if d is None:
                        problems.append((name, f"unknown registry domain {dom}"))
                    elif not any(f.table.split(".")[-1] == t and f.column == c for e in d.fields for f in d.fields[e].values()):
                        problems.append((name, f"registry domain {dom} is not fed by this column"))
                elif ref.startswith("R-") and rules is not None and ref not in rules:
                    problems.append((name, f"rule {ref} never applied (out/rules.tsv)"))
            if not m.refs:
                problems.append((name, "converted without a cited rule or registry domain"))
        used_acks = set()
        alerts = [("cpp", k, d) for k, d in det["cpp"].get(name, [])]
        alerts += [("data", k, f"{p}{' ' + g if g else ''}: {d}") for k, p, g, d in det["data"].get(name, [])]
        for origin, kind, detail in alerts:
            used_acks.add(kind)
            res = _resolution(m, origin, kind)
            if res is None and kind in m.ack:
                res = "ack: " + m.ack[kind]
            if res is None:
                problems.append((name, f"unresolved {origin} alert {kind} [{m.status}]: {detail}"))
            else:
                resolved.append((name, origin, kind, detail, res))
        for k in set(m.ack) - used_acks:
            problems.append((name, f"stale ack {k} (no such alert any more)"))
    present = {(n, f"cpp.{k}") for n, al in det["cpp"].items() for k, _ in al}
    present |= {(n, f"data.{a[0]}") for n, al in det["data"].items() for a in al}
    for n, k in M.CALIBRATION:
        if (n, k) not in present:
            problems.append((n, f"calibration: the known case {k} is no longer detected"))
    for (t, c) in sorted(set(M.COLUMNS) - set(kept)):
        problems.append((f"{t}.{c}", "status for a column that is not kept (stale)"))
    return problems, resolved, counts


def _resolution(m, origin: str, kind: str) -> str | None:
    s = m.status
    raw_data = kind in DATA_KINDS
    if s == "problem":
        return "problem: listed as a known error"
    if s == "per_expansion_id":
        return "per_expansion_id: " + (m.changes or "values read with the enum / DBC of their own expansion")
    if s == "converted":
        if raw_data or origin == "cpp":
            return "converted by " + ", ".join(m.refs)
        return None                     # semantic.* / converted.*: the conversion must make it silent (or ack)
    if s == "revised" and raw_data:
        return "revised: " + m.proof
    if s == "ref" and raw_data:
        return "ref: the target is versioned by its own key (D24)"
    if s in ("text", "single") and origin == "cpp" and kind == "unknown":
        return f"{s}: nothing to compare between cores"
    if s == "text" and origin == "cpp" and kind == "reader":
        return "text not read by that core: never shown by it (locales: integration D12 / D21 decides what is kept)"
    if s == "key" and origin == "cpp":
        return "key: identifier of the row (D24: same id = same entity, recycled ids in meta_recycled_id)"
    return None


def cmdb_go_layout() -> list[str]:
    """meta_go_type_field of out/cmdb.sqlite (the meaning cmdb declares for each data slot) against the
    GameObjectInfo union of each core: field name per (type, index, expansion), unit ms on autoCloseTime."""
    import sqlite3

    import cpp_columns as C
    db = ROOT / "out/cmdb.sqlite"
    if not db.exists():
        return []
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT go_type, data_index, expansion_mask, field_name, unit FROM meta_go_type_field").fetchall()
    except sqlite3.Error:
        return []
    bad = defaultdict(list)
    for t, i, mask, name, unit in rows:
        for e in EXPS:
            if not mask & src.BIT[e]:
                continue
            f = C.go_layout(e).get(t, {}).get(i)
            want = f[0] if f else f"data{i}"
            if name != want:
                bad[t].append(f"{e}:{i}={name}/{want}")
            elif want == "autoCloseTime" and unit != "ms":
                bad[t].append(f"{e}:{i} autoCloseTime without unit ms")
    return [f"meta_go_type_field type {t}: {len(v)} slot(s) differ from the cores (cmdb/core) {' '.join(v[:6])}"
            + (" …" if len(v) > 6 else "") for t, v in sorted(bad.items())]


# ------------------------------------------------------------------ dropped columns

# Drop reasons that are decisions (scripts / movement D4, pools D5, pre-CLS D7, D13, D17, D32...), or a move of the
# value elsewhere (-> locale table, renamed key, split table): the check below does not apply to them.
DECIDED = re.compile(r"\bD\d+\b|pre-CLS|OLD|becomes|->|^= |scission")


def dropped_read_problems(rows: list[dict] | None = None) -> list[tuple[str, str]]:
    """Columns dropped by cmdb (status `dropped`) for a factual reason (read by no core, constant...) that a core
    of the snapshot does use (C++ uses beyond the load) while their data is not constant in that expansion: the
    drop would lose values the game reads (16/12: creature_template.ImmunityFlags, instance_template.ghostEntrance*,
    both found once the cores were read at the snapshot commit)."""
    import cpp_columns as C
    data = Data()
    out = []
    if rows is None:
        with open(TSV, encoding="utf-8") as fh:
            rows = [r for r in csv.DictReader(fh, delimiter="\t") if r["status"] == "dropped"]
    for r in rows:
        t, c, why = r["source_table"], r["source_column"], r["target_or_reason"]
        if DECIDED.search(why):
            continue
        for e in r["presence_vtw"].replace("-", ""):
            sig = C.signature(e, t, c)
            if not sig or not (sig.lines or any(rd.loader == "query" for rd in sig.reads)):
                continue                        # not read, or loaded into a struct member nothing reads
            tn = data.table_name(e, t)
            schema, tbl = src.split_table(tn)
            n = data.conn[e].execute(f'SELECT COUNT(DISTINCT "{c}") FROM "{schema}"."{tbl}"').fetchone()[0]
            if n > 1:
                out.append((f"{t}.{c}", f"dropped ({why}) but used by the {e} core of the snapshot "
                                        f"({sig.lines} lines) with {n} distinct values: values the game reads are lost"))
    return out


# ------------------------------------------------------------------ output

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--column", help="table.column: everything about one column")
    ap.add_argument("--markdown", action="store_true", help="tables of the meaning report (Markdown)")
    a = ap.parse_args()
    t0 = time.time()
    kept = kept_columns()
    det = detect(kept, not a.no_cache)
    problems, resolved, counts = resolve(kept, det)
    problems += [("gameobject_template.data*", "KNOWN ERROR " + x) for x in cmdb_go_layout()]
    problems += dropped_read_problems()
    if a.column:
        t, c = a.column.split(".", 1)
        m = M.COLUMNS.get((t, c))
        print(f"{a.column}: kept {kept.get((t, c))}\n  status: {m}\n  read: {det['how'].get(a.column)}")
        for x in resolved:
            if x[0] == a.column:
                print(f"  {x[1]} {x[2]}: {x[3]}\n      -> {x[4]}")
        for n, p in problems:
            if n == a.column:
                print(f"  PROBLEM {p}")
        return 0
    if a.markdown:
        return markdown(kept, det, resolved, counts)
    by_kind = Counter(f"{o}.{k}" for _, o, k, _, _ in resolved) + Counter(
        p.split()[1] + "." + p.split()[3] for _, p in problems if p.startswith("unresolved"))
    if a.verbose:
        for n, o, k, d, r in resolved:
            print(f"  {n}  {o}.{k}: {d[:150]}\n      -> {r[:150]}")
    for n, p in problems[: (None if a.verbose else 40)]:
        print(f"FAIL {n}: {p[:220]}")
    if len(problems) > 40 and not a.verbose:
        print(f"… {len(problems) - 40} more problems (-v)")
    sec = det.get("seconds", {})
    print("statuses: " + " ".join(f"{s}={n}" for s, n in sorted(counts.items(), key=lambda x: -x[1]))
          + f"  | alerts: {sum(by_kind.values())} (" + " ".join(f"{k}={n}" for k, n in sorted(by_kind.items())) + ")"
          + f"  | detectors cpp {sec.get('cpp', '?')}s data {sec.get('data', '?')}s")
    ok = not problems
    print(f"{'OK' if ok else 'FAIL'}  meaning: {len(kept)} kept columns, {sum(counts.values())} with a status, "
          f"{len(resolved)} alerts resolved, {len(problems)} problem(s)  ({time.time() - t0:.1f}s)")
    return 0 if ok else 1


def markdown(kept, det, resolved, counts) -> int:
    print("| Statut | Colonnes |\n|---|---|")
    for s, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"| `{s}` | {n} |")
    print("\n| Column | Origin | Alert | Detail | Resolution |\n|---|---|---|---|---|")
    for n, o, k, d, r in resolved:
        print(f"| `{n}` | {o} | {k} | {d[:140].replace('|', '/')} | {r[:120].replace('|', '/')} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
