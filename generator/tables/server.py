"""Server tables: string ids, world states, GM commands, reserved names, Warden scans, server strings."""
from __future__ import annotations

from .. import merge_sets as sets
from ..normalize import same


def build(ctx) -> None:
    n = ctx.norm
    sets.identity(ctx, "string_id", "string_id")
    sets.write(ctx, "string_id_version", n.rows("string_id", {"string_id": ("Id", same), "name": ("Name", same)}))
    sets.write(ctx, "worldstate_name", n.rows("worldstate_name", {"worldstate_id": ("Id", same), "name": ("Name", same)}))
    sets.identity(ctx, "worldstate_expression", "worldstate_expression")
    sets.write(ctx, "worldstate_expression_version", n.rows("worldstate_expression", {
        "worldstate_expression_id": ("Id", same), "expression": ("Expression", same)}))
    sets.write(ctx, "command", n.rows("command", {"name": ("name", same), "security": ("security", same),
                                                  "help": ("help", n.ntext("command.help"))}))
    sets.write(ctx, "reserved_name", n.rows("reserved_name", {"name": ("name", same)}))
    sets.write(ctx, "warden_scan", n.rows("warden_scans", {
        "id": ("id", same), "scan_type": ("type", same), "target_text": ("str", n.ntext("warden.str")),
        "data_hex": ("data", n.ntext("warden.data")), "address": ("address", same), "length": ("length", same),
        "expected_result": ("result", n.ntext("warden.result")), "flags": ("flags", ctx.flags.fn("warden_scan.flags")),
        "comment": ("comment", n.ntext("warden.comment"))}))
    sets.identity(ctx, "server_string", "server_string")
    sets.write(ctx, "server_string_version", n.rows("mangos_string", {
        "server_string_id": ("entry", same), "content": ("content_default", same)}))
