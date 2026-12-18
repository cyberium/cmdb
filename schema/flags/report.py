"""Generates the tables of docs/FLAGS.md from the registry, the cores and the sources (read-only).

    python3 -I schema/flags/report.py            # rewrites the block between the GENERATED markers

Per domain and semantic flag: status, and per expansion the legacy projection (hex mask, or =value
for single-value fields), the number of source rows having it, the enumerator names of that core when
they differ from the flag name, and the references to them in the core (server code + ScriptDevAI).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from schema import flags as F  # noqa: E402
from schema.flags import census, cpp  # noqa: E402
from schema.flags.model import EXPANSIONS  # noqa: E402

DOC = ROOT / "docs/FLAGS.md"
BEGIN, END = "<!-- BEGIN GENERATED: python3 -I schema/flags/report.py -->", "<!-- END GENERATED -->"


def _names_at(d, e: str, field: str, key: int) -> list[str]:
    main = d.fields[e][field]
    if field != d.main_field(e):
        return []
    out = []
    for en in d.enums.get(e, ()):
        if main.kind in ("enum", "enum0"):
            out += cpp.enum_values(e, en).get(key, [])
        elif d.id_offset is not None:
            out += cpp.enum_values(e, en).get(key + d.id_offset, [])
        else:
            out += cpp.single_bits(e, en).get(key, [])
    return [n for n in out if not n.endswith("_NONE")]


def _refs(d, e: str, names: list[str]) -> tuple[int, int]:
    core = scripts = 0
    for n in names:
        for en in d.enums.get(e, ()):
            c, s = cpp.refs(e, n, en)
            core, scripts = core + c, scripts + s
    return core, scripts


def _count(d, e: str, field: str, key: int) -> int:
    f = d.fields[e][field]
    if f.kind in ("enum", "enum0"):
        return census.value_counts(e, f.table, field).get(key, 0)
    if f.kind == "bool":
        return census.value_counts(e, f.table, field).get(1, 0)
    return census.bit_counts(e, f.table, field).get(key, 0)


def _short(d, n: str) -> str:
    return n[len(d.prefix):] if d.prefix and n.startswith(d.prefix) else n


def domain_table(d) -> list[str]:
    exps = [e for e in EXPANSIONS if e in d.fields]
    lines = [f"### `{d.name}`", ""]
    src = "; ".join(f"{e}: " + ", ".join(f"`{f.table}.{c}`" + ("" if f.kind == "bits" else f" ({f.kind})")
                                        + (f" null={f.null_value}" if f.null_value is not None else "")
                                        for c, f in d.fields[e].items()) for e in exps)
    lines.append(f"Legacy: {src}. Enums: " + "; ".join(f"{e}: {', '.join(d.enums.get(e, ())) or '—'}" for e in EXPANSIONS) + ".")
    lines.append(f"Client: {d.client}.")
    if d.notes:
        lines.append(d.notes)
    lines += ["", "| bit | flag | status | v | t | w | meaning (enumerators when they differ) |", "|---:|---|---|---|---|---|---|"]
    for fl in sorted(d.flags, key=lambda f: (f.sem is None, f.sem if f.sem is not None else 99, f.name)):
        cells, aliases = [], {}
        for e in EXPANSIONS:
            projs = fl.proj.get(e, ())
            if e not in d.fields or not projs:
                cells.append("~" if e in fl.inert else "—")
                continue
            parts = []
            for p in projs:
                f = d.fields[e][p.field]
                key = f"={p.bit}" if f.kind in ("enum", "enum0") else (p.field if f.kind == "bool" else f"0x{1 << p.bit:x}")
                if p.field != d.main_field(e) and f.kind != "bool":
                    key = f"{p.field}:{key}"
                names = _names_at(d, e, p.field, p.bit)
                core, scripts = _refs(d, e, names)
                n = _count(d, e, p.field, p.bit)
                txt = f"{key} ·{n}" + (f" ·r{core}+{scripts}" if names else "")
                parts.append(txt)
                if names:
                    aliases[e] = "\\|".join(_short(d, x) for x in names)
            st = fl.status_in(e)
            cell = " + ".join(parts) + (f" ({st})" if st != fl.status else "")
            cells.append(cell)
        default = fl.name.upper()
        alias_txt = ""
        if aliases and set(aliases.values()) != {default}:
            if len(set(aliases.values())) == 1:
                alias_txt = f" `{next(iter(aliases.values()))}`"
            else:
                alias_txt = " " + " ".join(f"{e}:`{a}`" for e, a in aliases.items())
        bit = "–" if fl.sem is None else str(fl.sem)
        lines.append(f"| {bit} | `{fl.name}` | {fl.status} | {cells[0]} | {cells[1]} | {cells[2]} | {fl.meaning}{alias_txt} |")
    return lines + [""]


def summary() -> list[str]:
    sys.path.insert(0, str(ROOT / "tests"))
    import test_flags as T  # noqa: E402
    rt = T.roundtrip_all()
    lines = ["| domain | exps | stored flags | max bit | remapped | rows v / t / w | R-FLAG-NOOP + R-MASK-ALL v / t / w |",
             "|---|---|---:|---:|---|---|---|"]
    for d in F.DOMAIN_LIST:
        stored = [f for f in d.flags if f.sem is not None]
        mx = max((f.sem for f in stored), default=-1)
        exps = "".join(e for e in EXPANSIONS if e in d.fields)
        rows = " / ".join(str(rt[(d.name, e)]["rows"]) if (d.name, e) in rt else "—" for e in EXPANSIONS)
        dropped = " / ".join(str(sum(rt[(d.name, e)]["rules"].values())) if (d.name, e) in rt else "—" for e in EXPANSIONS)
        lines.append(f"| `{d.name}` | {exps} | {len(stored)} | {mx} | {'yes' if d.name in F.REMAPPED else ''} | {rows} | {dropped} |")
    tot = {e: [0, 0, 0] for e in EXPANSIONS}
    for (_, e), r in rt.items():
        tot[e][0] += r["rows"]
        tot[e][1] += r["exact"]
        tot[e][2] += sum(r["errors"].values()) + sum(r["invalid"].values())
    lines += ["", "Round trip `to_legacy(to_semantic(x)) == x` on the sources (rows × domains): "
              + "; ".join(f"**{e}** {tot[e][1]} / {tot[e][0]} exact, {tot[e][0] - tot[e][1]} under R-FLAG-NOOP / R-MASK-ALL, {tot[e][2]} errors"
                          for e in EXPANSIONS) + "."]
    return lines


def generate() -> str:
    out = [BEGIN, "", "## Appendix A — Generated summary", ""]
    out += summary()
    out += ["", "## Appendix B — Generated tables per domain", "",
            "Cell: legacy projection (`0x…` mask, `=n` single value, boolean column) · source rows "
            "that set it · `r` C++ references (server code + ScriptDevAI scripts) to the enumerators of that core; "
            "`—` absent from the expansion (refused by the auditor), `~` absent but inert; `(status)` = status specific "
            "to that expansion. Bit `–`: never stored.", ""]
    for d in F.DOMAIN_LIST:
        out += domain_table(d)
    out.append(END)
    return "\n".join(out)


def main() -> int:
    block = generate()
    text = DOC.read_text() if DOC.exists() else f"# FLAGS\n\n{BEGIN}\n{END}\n"
    if BEGIN in text and END in text:
        head, rest = text.split(BEGIN, 1)
        _, tail = rest.split(END, 1)
        text = head + block + tail
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    DOC.write_text(text)
    print(f"{DOC}: {len(block.splitlines())} generated lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
