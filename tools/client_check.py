"""Does what an update writes exist in the game client of each expansion? A local check: it needs a client database.

    python3 -I tools/client_check.py updates/pending/<name>.sql   # what the update writes (it is not applied)
    python3 -I tools/client_check.py                               # every row of the base (out/db.sqlite)
    ... --client FILE   --base out/db.sqlite   -n 3

The files of the client (maps, factions, emotes, models...) are not part of this repository, so the robot cannot run
this check. To have it, put a client database at `client/client-db.sqlite` (a link is fine), or give its path with
--client or the variable CMDB_CLIENT_DB. Without it nothing is checked and the command succeeds: it says so.

A client database holds one table per DBC file, named dbc_<file>, one row per (ID, expansion_mask) with the bits of
meta_expansion (1 vanilla, 2 tbc, 4 wotlk), and a table meta_expansion (expansion_mask, code, client_build). It must be
made from the clients 5875, 8606 and 12340. A file it does not hold is reported as not checked.

A finding is not always an error: a server may use a spell or a faction that its client does not know. A row that the
update did not change is never reported.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import content_rules as CR  # noqa: E402
import update_proof  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

DEFAULT = ROOT / "client/client-db.sqlite"
BUILDS = {CR.V: 5875, CR.T: 8606, CR.W: 12340}
MISSING, NO_CLIENT = 1, "client check: skipped, no client database (client/client-db.sqlite, see tools/client_check.py)"

# client file -> {table: columns that hold one of its numbers}. 0 and NULL mean none, except for a map (0 = Eastern
# Kingdoms, which every client has).
REFERENCES: dict[str, dict[str, str]] = {
    "map": {"creature": "map_id", "gameobject": "map_id", "areatrigger_teleport_version": "target_map_id",
            "world_safe_loc_version": "map_id", "game_tele": "map_id", "player_create_info": "map_id",
            "instance_template": "map_id", "instance_ghost_entrance": "map_id ghost_map_id", "instance_access": "map_id",
            "instance_encounter_version": "map_id", "spell_target_position": "map_id", "item_template": "map_id",
            "quest_template": "point_map_id", "quest_poi": "map_id", "battleground_event": "map_id"},
    "area_table": {"item_template": "area_id", "game_weather": "zone_id", "graveyard_zone": "ghost_zone_id",
                   "skill_fishing_base_level": "area_id", "player_create_info": "zone_id", "spell_area": "area_id",
                   "quest_template": "zone_or_sort", "spell": "area_id"},
    "faction_template": {"creature_template": "faction", "gameobject_template": "faction",
                         "creature_spawn_template_version": "faction"},
    "faction": {"creature_onkill_reputation": "faction_id_1 faction_id_2",
                "item_template": "required_reputation_faction", "quest_reward_reputation": "faction_id",
                "quest_template": "rep_objective_faction required_min_rep_faction required_max_rep_faction",
                "reputation_reward_rate": "faction_id", "reputation_spillover": "faction_id target_faction_id"},
    "emotes": {"creature_template": "emote_id", "creature_spawn_addon": "emote_id", "quest_emote": "emote_id",
               "broadcast_text_version": "emotes_id emote_id_1 emote_id_2 emote_id_3", "creature_quest_greeting": "emote_id",
               "gameobject_quest_greeting": "emote_id"},
    "creature_display_info": {"creature_template": "mount_display_id", "creature_spawn_addon": "mount_display_id",
                              "creature_model": "display_id", "creature_spawn_template_version": "display_id",
                              "creature_model_info": "other_gender_display_id alternative_display_id",
                              "creature_model_race": "racial_display_id", "game_event_creature_data": "display_id"},
    "item_display_info": {"item_template": "display_id"},
    "creature_type": {"creature_template": "creature_type"},
    "skill_line": {"item_template": "required_skill", "quest_template": "required_skill",
                   "trainer_list_spell": "required_skill", "player_create_skill": "skill_id"},
    "spell_cast_times": {"spell": "casting_time_index"},
    "spell_duration": {"spell": "duration_index"},
    "spell_range": {"spell": "range_index"},
    "spell_icon": {"spell": "spell_icon_id", "instance_encounter_version": "spell_icon_id"},
    "spell_dispel_type": {"spell": "dispel"},
    "spell_mechanic": {"spell": "mechanic", "spell_effect": "mechanic"},
    "spell_radius": {"spell_effect": "radius_index"},
}
# a column that names a row of this client file in some expansions only
ONLY = {("spell", "area_id"): CR.T}                 # WotLK: a row of area_group


class ClientError(RuntimeError):
    """The client database cannot be used."""


def find(given: str | None = None) -> Path | None:
    """The client database: --client, then CMDB_CLIENT_DB, then client/client-db.sqlite. A path given but wrong is an
    error; no database at the default place is not."""
    asked = given or os.environ.get("CMDB_CLIENT_DB")
    if asked:
        if not Path(asked).is_file():
            raise ClientError(f"no client database at {asked}")
        return Path(asked)
    return DEFAULT if DEFAULT.is_file() else None


def load(path: Path) -> dict[str, dict[int, set]]:
    """{client file: {expansion bit: numbers}} for the files of REFERENCES that the database holds."""
    conn = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        builds = dict(conn.execute("SELECT expansion_mask, client_build FROM meta_expansion"))
        wrong = {b: n for b, n in builds.items() if BUILDS.get(b) != n}
        if wrong or not builds:
            raise ClientError(f"{path}: made from other clients than {BUILDS}: {builds}")
        have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        out: dict[str, dict[int, set]] = {}
        for name in REFERENCES:
            if f"dbc_{name}" not in have:
                continue
            ids: dict[int, set] = {}
            for n, mask in conn.execute(f'SELECT ID, expansion_mask FROM "dbc_{name}"'):
                for b in BUILDS:
                    if mask & b:
                        ids.setdefault(b, set()).add(n)
            out[name] = ids                       # an expansion without a row of this file is not checked
        return out
    except sqlite3.Error as ex:
        raise ClientError(f"{path}: not a client database: {ex}") from None
    finally:
        conn.close()


def links(client: dict[str, dict[int, set]]) -> list[CR.Link]:
    out = []
    for name, tables in REFERENCES.items():
        ids = client.get(name)
        if ids is None:
            continue
        for table, cols in tables.items():
            for col in cols.split():
                only = ONLY.get((table, col), sum(BUILDS))
                out.append(CR.Link(table, col, CR.WARN, f"the client file {name}",
                                   lambda rd, b, i=ids, m=only: i.get(b) if b & m else None, (),
                                   lambda r, c=col: r[c] > 0))       # below 0: another meaning (a quest sort, any map)
    return out


def not_checked(client: dict[str, dict[int, set]]) -> list[str]:
    out = []
    for name in REFERENCES:
        gone = [CR.CODE[b] for b in BUILDS if not client.get(name, {}).get(b)]
        if gone:
            out.append(f"{name} ({', '.join(gone)})")
    return out


def compare(client_db: Path, before: Path, after: Path) -> list[CR.Finding]:
    """What `after` holds that its clients do not know, and `before` did not hold."""
    client = load(client_db)
    changes = update_proof.changed_rows(before, after)
    with CmdbReader(before) as a, CmdbReader(after) as b:
        return CR.new_findings(a, b, CR.touched_keys(b, changes), [], links(client))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("update", nargs="?", type=Path)
    ap.add_argument("--client")
    ap.add_argument("--base", type=Path, default=ROOT / "out/db.sqlite")
    ap.add_argument("-n", type=int, default=3, help="examples per column")
    a = ap.parse_args(argv)
    try:
        path = find(a.client)
        if path is None:
            print(NO_CLIENT)
            return 0
        client = load(path)
        if a.update:
            import updates                                   # here: updates.py uses this module too
            with tempfile.TemporaryDirectory() as tmp:
                after = Path(tmp) / "after.sqlite"
                res = updates.check(a.update, a.base, out_base=after, verbose=False)
                if not res["accepted"]:
                    print("\n".join(updates._summary(res)))
                    return 1
                found = compare(path, a.base, after)
        else:
            with CmdbReader(a.base) as rd:
                found = CR.findings(rd, None, [], links(client))
    except ClientError as ex:
        print(f"client check: {ex}")
        return 2
    for line in not_checked(client):
        print(f"not checked, missing from the client database: {line}")
    print(f"client check: {len(found)} value(s) unknown to the client")
    for line in CR.grouped(found, a.n):
        print("  " + line)
    return MISSING if found and a.update else 0


if __name__ == "__main__":
    sys.exit(main())
