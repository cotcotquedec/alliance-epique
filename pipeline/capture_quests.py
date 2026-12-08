"""Quest texts captured in game (D1) into the zone registries: the text the game showed fills what the base lacks.

The addon captures the start text at QUEST_DETAIL (`ForeverSpeechCaptures.quests`: title, description, objectives,
giver) and the completion text at QUEST_COMPLETE (`ForeverSpeechCaptures.completions`). For each captured quest that a
registry holds (data/zones/**/quests.json):

- the capture is kept under `capture` (`detail`, `complete`), never the player's name: it proves the quest exists in
  Forever (the sync never retires it, pipeline/foreverdb/sync.py);
- a text the registry lacks (name, description, objectives, completion) is filled from it, channel and origin
  `capture` (`source.texts`, `source.origins`); the base import keeps it (pipeline/foreverdb/importer.py);
- a text the registry already has is never replaced (D13): when the capture differs from it (a quest Forever
  rewrote), it is listed, redoing it is a human decision;
- a quest with no giver (or ender) NPC in the registry gets the captured one, if the game said it is a creature;
- a captured quest no registry holds (new in Forever, absent from the Forever Database) is added, status
  `capture_only`, when the QuestieDB addon of the game knows it (`node tools/questiedb.ts` exports it to
  .data/questiedb/forever.json): its category comes from QuestieDB's zone (else `uncategorized`), its givers, enders,
  levels and side too; its texts from the capture, else its quest log name and objectives from QuestieDB (channel
  `questiedb`, replaced by the next capture). Its speaker NPCs missing from the category get a minimal record
  (name, title, side, sex from the capture; no 3D model, no game voice). A zone the catalogue does not know takes the
  zone of the quest's NPCs.
- `add_missing`: the QuestieDB quests that nobody captured yet (Alliance or both sides; all, or one zone's), added status
  `incomplete`: name, objectives, givers, enders, level, side; description and completion missing until a capture.
  The sync keeps them (no `foreverdb` source: "other source", pipeline/foreverdb/sync.py).

The captured text is the one the player saw: their name, class and race were put in by the game. The name becomes
`<nom>` (always a form of address, pipeline/narration.py); the class and the race only when they are a form of
address (", guerrier." / "brave voleur !"), never in a sentence ("un guerrier sans égal"). The gender agreements are
those of the capturing character: no `<m/f>` variant can be rebuilt (D8), the capture records `player_sex`.

    python -m pipeline.captures quests "<SavedVariables>/ForeverSpeech.lua" [--zones DIR] [--dry-run] [--json]
    python -m pipeline.captures questiedb (--all | --area 16591) [--zones DIR] [--dry-run] [--json]
"""

from __future__ import annotations

import collections
import difflib
import re
from pathlib import Path

from pipeline import storage
from pipeline.foreverdb.importer import convert_text
from pipeline.quests import registry as quest_registry
from pipeline.text import looks_english
from pipeline.wowhead.parse import placeholders

CAPTURE_ONLY = "capture_only"
QUESTIEDB = storage.REPO_ROOT / ".data" / "questiedb" / "forever.json"  # tools/questiedb.ts
FALLBACK_ZONE = "uncategorized"
NPC_SEX = {2: "male", 3: "female"}  # UnitSex
FILLED_BY_US = ("capture", "client_cache", "wowdata", "questiedb")  # texts filled by us: no difference listed
UNDER_CAPTURE = ("questiedb",)  # channels whose text any game text replaces (QuestieDB: the quest log's name, objectives)
SAME = 0.85  # word similarity at or above which a captured text is the registry's (punctuation, spacing, names)
FILLS = {"detail": {"description": "text", "objectives": "objectives"}, "complete": {"completion": "text"}}
SPEAKERS = {"detail": ("starters", "giverID", "giverName", "giverType"),
            "complete": ("enders", "enderID", "enderName", "enderType")}
ADDRESS_BEFORE = r"(?:,\s*|\b(?:brave|jeune|digne|noble|cher|chère|vaillant|vaillante|courageux|courageuse)\s+)"


def _entries(table) -> list[dict]:
    """A capture table (questID -> capture, or a list) as a flat list of captures."""
    values = table.values() if isinstance(table, dict) else (table or [])
    out = []
    for value in values:
        out.extend(v for v in (value if isinstance(value, list) else [value]) if isinstance(v, dict))
    return out


def latest(captures: dict) -> dict[tuple[int, str], dict]:
    """(questID, kind) -> the most recently seen capture."""
    out: dict[tuple[int, str], dict] = {}
    for kind, table in (("detail", "quests"), ("complete", "completions")):
        for cap in _entries(captures.get(table)):
            qid = cap.get("questID")
            if not isinstance(qid, int) or not (cap.get("text") or "").strip():
                continue
            seen = out.get((qid, kind))
            if seen is None or (cap.get("lastSeen") or 0) >= (seen.get("lastSeen") or 0):
                out[(qid, kind)] = cap
    return out


def _word(value: str) -> str:
    return r"(?<![\w])" + re.escape(value) + r"(?![\w])"


def impersonal(text: str | None, cap: dict) -> str | None:
    """The captured text with the player put back as markers: name -> <nom>; class, race -> <classe>, <race> when
    they address the player."""
    text = convert_text(text)
    if not text:
        return None
    name = (cap.get("playerName") or "").strip()
    if name:
        text = re.sub(_word(name), "<nom>", text, flags=re.IGNORECASE)
    for key, marker in (("playerClass", "<classe>"), ("playerRace", "<race>")):
        value = (cap.get(key) or "").strip()
        if value:
            text = re.sub(f"({ADDRESS_BEFORE}){_word(value)}(?=\\s*[.!?,…])", lambda m: m.group(1) + marker, text,
                          flags=re.IGNORECASE)
    return text


def similarity(a: str, b: str) -> float:
    def tokens(s: str) -> list[str]:
        return re.findall(r"\w+", re.sub(r"<[^>]*>", " ", s.lower()))
    return difflib.SequenceMatcher(None, tokens(a), tokens(b), autojunk=False).ratio()


def _capture_record(cap: dict, kind: str, texts: dict[str, str | None]) -> dict:
    _, id_key, name_key, type_key = SPEAKERS[kind]
    # a quest started by an item: the game names the player as the giver, never kept
    player = cap.get(type_key) == "Player" or (cap.get(name_key) or "") == (cap.get("playerName") or None)
    return {"texts": texts, "npc": cap.get(id_key) or cap.get("npcID"),
            "npc_name": None if player else cap.get(name_key),
            "npc_type": cap.get(type_key), "npc_sex": cap.get("npcSex"), "player_sex": cap.get("playerSex"),
            "zone": cap.get("zone"), "map_id": cap.get("mapID"), "client": cap.get("client"),
            "first_seen": cap.get("firstSeen"), "last_seen": cap.get("lastSeen")}


def fill(record: dict, texts: dict[str, str | None], channel: str, result: dict) -> None:
    """Put each text the record lacks (channel and origin `channel`); a text it has is kept, listed in
    result["differs"] when it differs (D13). Shared with the client cache import (pipeline/client_cache.py)."""
    source = record.setdefault("source", {})
    channels, origins = source.setdefault("texts", {}), source.setdefault("origins", {})
    for field, value in texts.items():
        if not value:
            continue
        current = record.get(field)
        if current and channel not in UNDER_CAPTURE and channels.get(field) in UNDER_CAPTURE:
            current = None
        if current:
            if channels.get(field) not in FILLED_BY_US and field != "name":
                score = similarity(current, value)
                if score < SAME:
                    result["differs"].append((field, round(score, 2)))
            continue
        if looks_english(value):
            continue
        record[field] = value
        channels[field], origins[field] = channel, channel
        result["filled"].append(field)


def refresh(record: dict) -> None:
    """Placeholders, missing fields and status after texts changed (a quest known only from captures stays so)."""
    record["placeholders"] = sorted(set(placeholders(record.get("description")) +
                                        placeholders(record.get("objectives"))))
    record["missing"] = quest_registry.missing_fields(record)
    if record.get("status") != CAPTURE_ONLY:
        record["status"] = "incomplete" if record["missing"] else "complete"


def apply(record: dict, kind: str, cap: dict) -> dict:
    """Merge one capture into one registry record (in place). Returns what happened: filled fields, differing
    fields (with their similarity), speaker added."""
    texts = {field: impersonal(cap.get(key), cap) for field, key in FILLS[kind].items()}
    if kind == "detail":
        texts["name"] = convert_text(cap.get("title"))
    result: dict = {"filled": [], "differs": [], "speaker": None}
    fill(record, texts, "capture", result)
    list_key, id_key, name_key, type_key = SPEAKERS[kind]
    npc = cap.get(id_key)
    if not any(s.get("type") == "npc" for s in record.get(list_key) or []) and isinstance(npc, int) \
            and cap.get(type_key) == "Creature":
        record[list_key] = [{"type": "npc", "id": npc, "name": cap.get(name_key)}] + list(record.get(list_key) or [])
        result["speaker"] = npc
    record["capture"] = {**(record.get("capture") or {}), kind: _capture_record(cap, kind, texts)}
    refresh(record)
    return result


# --- quests no registry holds -------------------------------------------------------------------

def load_questiedb(path: Path | None = None) -> dict | None:
    """The QuestieDB export (tools/questiedb.ts), or None when it was never made."""
    data = storage.read_json(path or QUESTIEDB)
    return data if data and data.get("quests") else None


def questiedb_stamp(qdb: dict) -> str:
    meta = qdb.get("meta") or {}
    return f"questiedb {meta.get('version')} {(meta.get('commit') or '')[:7]}".strip()


def category_of(zone: int | None, catalog: dict, parents: dict | None = None) -> str:
    """Catalogue key of a QuestieDB zone (AreaTable ID, or QuestSort ID < 0): the category with that ID, else the
    first one up the zone's parent chain (the Forever Database's zones.json), else uncategorized."""
    by_id = {int(z["id"]): key for key, z in catalog["zones"].items()}
    seen = 0
    while zone is not None and seen < 12:
        if int(zone) in by_id:
            return by_id[int(zone)]
        zone = ((parents or {}).get(str(zone)) or {}).get("parent")
        seen += 1
    return FALLBACK_ZONE


def _speakers(refs: dict, npcs: dict, kinds: tuple[str, ...]) -> list[dict]:
    out = []
    for kind in kinds:
        for sid in refs.get(kind) or []:
            npc = (npcs.get(str(sid)) or {}) if kind == "npc" else {}
            out.append({"type": kind, "id": sid, "name": npc.get("name_fr") or npc.get("name")})
    return out


def new_record(qid: int, quest: dict, npcs: dict, zone_id: int | None, stamp: str) -> dict:
    """A quest seen in game that no registry holds, from QuestieDB's facts (no text: the captures bring them)."""
    record = {"id": qid, **dict.fromkeys(quest_registry.TEXT_FIELDS),
              "starters": _speakers(quest.get("starters") or {}, npcs, ("npc", "object", "item")),
              "enders": _speakers(quest.get("enders") or {}, npcs, ("npc", "object")),
              "zone_id": zone_id, "level": quest.get("level"), "reqlevel": quest.get("reqlevel"),
              "side": quest.get("side") if quest.get("side") in ("alliance", "horde", "both") else None,
              "xp": None, "money": None, "forever": {"status": "new", "patch": None}, "placeholders": [],
              "not_french": [], "wowhead": None, "capture": None,
              "source": {"questiedb": stamp, "texts": {}, "origins": {}}, "status": CAPTURE_ONLY}
    record["missing"] = quest_registry.missing_fields(record)
    return record


def new_npc(nid: int, npc: dict, caps: list[dict], stamp: str) -> dict:
    """A speaker NPC of a new quest: QuestieDB's name, title and side, the capture's name and sex."""
    name = next((c.get("name") for c in caps if c.get("name")), None)
    sex = next((NPC_SEX.get(c.get("sex")) for c in caps if NPC_SEX.get(c.get("sex"))), None)
    react = npc.get("react") or ""
    record = {
        "id": nid, "name": name or npc.get("name_fr") or npc.get("name"), "title": npc.get("title_fr"),
        "type": None, "classification": None,
        "react": {"alliance": 1 if "A" in react else None, "horde": 1 if "H" in react else None} if react else None,
        "faction": None, "zones": sorted({c["zone"] for c in caps if c.get("zone")}), "coords": {}, "levels": None,
        "display_id": None, "quests_started": npc.get("starts") or [], "quests_ended": npc.get("ends") or [],
        "forever": {"status": "new"},
        "voice": {"source": None, "kind": "unknown", "reason": "no_game_voice_data"}, "model": None,
        "sex": {"value": sex, "source": "capture"} if sex else None,
        "wowhead": None, "wowhead_classic": None, "source": {"questiedb": stamp, "capture": True},
    }
    record["missing"] = [f for f in ("name", "display_id") if not record[f]] + ["voice"]
    return record


def category_for(quest: dict, qdb_npcs: dict, catalog: dict, parents: dict | None = None) -> str:
    """The category of a QuestieDB quest: its zone's (category_of); a zone the catalogue and the Forever Database
    do not know (a new area of Forever) takes the zone of its first speaker NPC that has a category."""
    key = category_of(quest.get("zone"), catalog, parents)
    if key != FALLBACK_ZONE:
        return key
    for refs in (quest.get("starters") or {}, quest.get("enders") or {}):
        for nid in refs.get("npc") or []:
            npc_key = category_of((qdb_npcs.get(str(nid)) or {}).get("zone"), catalog, parents)
            if npc_key != FALLBACK_ZONE:
                return npc_key
    return FALLBACK_ZONE


def _catalog() -> tuple[dict, dict]:
    from pipeline.foreverdb.importer import DATA_DIR
    catalog = storage.read_json(storage.DATA_DIR / "zones.json") or {"zones": {}}
    return catalog, (storage.read_json(DATA_DIR / "zones.json") or {}).get("zones") or {}


def add_quests(qids: list[int], by_quest: dict[int, list], qdb: dict, zones_dir: Path, dry_run: bool,
               report: dict) -> None:
    """Quests no registry holds, from QuestieDB, into the category it gives them. With a capture: status
    capture_only, texts from the capture. Without one: status incomplete, the quest log's name and objectives only,
    description and completion missing (QuestieDB has no text; D5: nothing in English); the next capture fills them
    and replaces the QuestieDB texts (D10)."""
    from pipeline.npcs import registry as npc_registry
    catalog, parents = _catalog()
    stamp = questiedb_stamp(qdb)
    qdb_npcs = qdb.get("npcs") or {}
    by_category: dict[str, list[int]] = collections.defaultdict(list)
    for qid in qids:
        quest = (qdb.get("quests") or {}).get(str(qid))
        if quest is None:
            report["not_in_questiedb"].append(qid)
            continue
        by_category[category_for(quest, qdb_npcs, catalog, parents)].append(qid)
    for key, keys_qids in sorted(by_category.items()):
        zone = catalog["zones"].get(key) or {}
        folder = zones_dir / key
        quests_file = storage.read_json(folder / "quests.json") or {}
        npcs_file = storage.read_json(folder / "npcs.json") or {}
        quests, npcs = quests_file.get("quests") or {}, npcs_file.get("npcs") or {}
        heard: dict[int, list[dict]] = collections.defaultdict(list)
        for qid in keys_qids:
            captured = by_quest.get(qid) or []
            record = new_record(qid, qdb["quests"][str(qid)], qdb_npcs, zone.get("id"), stamp)
            for kind, cap in sorted(captured, key=lambda kc: kc[0] != "detail"):
                apply(record, kind, cap)
                _, id_key, name_key, type_key = SPEAKERS[kind]
                if cap.get(type_key) == "Creature" and isinstance(cap.get(id_key), int):
                    heard[cap[id_key]].append({"name": cap.get(name_key), "sex": cap.get("npcSex"),
                                               "zone": cap.get("zone")})
            # no start capture: the name the turn-in showed, else QuestieDB's quest log name and objectives
            result = {"filled": [], "differs": []}
            fill(record, {"name": next((convert_text(c.get("title")) for _, c in captured if c.get("title")),
                                       None)}, "capture", result)
            quest = qdb["quests"][str(qid)]
            fill(record, {"name": quest.get("name_fr"),
                          "objectives": "\n".join(quest.get("objectives_fr") or []) or None}, "questiedb", result)
            if not captured:
                record["status"] = "incomplete"
            refresh(record)
            if not captured and not record.get("completion"):
                record["missing"].append("completion")
            quests[str(qid)] = record
            report["added"].append({"quest": qid, "zone": key, "title": record.get("name"),
                                    "kinds": sorted(k for k, _ in captured), "missing": record["missing"]})
            for speaker in record["starters"] + record["enders"]:
                if speaker.get("type") == "npc":
                    heard.setdefault(speaker["id"], [])
        for nid, caps in sorted(heard.items()):
            if str(nid) in npcs:
                continue
            npcs[str(nid)] = new_npc(nid, qdb_npcs.get(str(nid)) or {}, caps, stamp)
            report["npcs_added"].append({"npc": nid, "zone": key, "name": npcs[str(nid)]["name"]})
        if dry_run:
            continue
        header = {"zone": key, "zone_id": zone.get("id"), "zone_name": zone.get("name"), "updated_at": storage.now()}
        quests = {int(k): v for k, v in quests.items()}
        npcs = {int(k): v for k, v in npcs.items()}
        storage.write_json(folder / "quests.json", {"schema": quest_registry.SCHEMA, "source": {}, **quests_file,
                                                    **header, "summary": quest_registry.summarize(quests),
                                                    "quests": storage.by_id(quests)})
        storage.write_json(folder / "npcs.json", {"schema": npc_registry.SCHEMA, "source": {}, **npcs_file, **header,
                                                  "summary": npc_registry.summarize(npcs),
                                                  "npcs": storage.by_id(npcs)})


def add_unknown(by_quest: dict[int, list], qdb: dict, zones_dir: Path, dry_run: bool, report: dict) -> None:
    """The captured quests no registry holds, into the category QuestieDB gives them (status capture_only)."""
    add_quests(report["unknown"], by_quest, qdb, zones_dir, dry_run, report)


def registry_quests(zones_dir: Path) -> dict[int, str]:
    """Every quest of the registries, with its category."""
    return {int(qid): str(path.parent.relative_to(zones_dir))
            for path in sorted(zones_dir.glob("**/quests.json"))
            for qid in (storage.read_json(path) or {}).get("quests") or {}}


NOT_IN_GAME = re.compile(r"^\s*<NYI>|\bNYI\b|DEPRECATED|UNUSED|zzOLD")  # QuestieDB names of quests never in game


def add_missing(qdb: dict, zones_dir: Path | None = None, dry_run: bool = False, area: int | None = None) -> dict:
    """The QuestieDB quests that no registry holds, Alliance or both sides, added without a capture (status
    incomplete, add_quests); with `area`, only those of one zone: its own zone, or the zone of one of its givers or
    enders (a quest given in the zone and sent elsewhere). Horde quests and quests never in game (<NYI>…) are left
    out; a quest a registry holds is never moved (D13)."""
    zones_dir = zones_dir or storage.ZONES_DIR
    qdb_npcs = qdb.get("npcs") or {}

    def of_area(quest: dict) -> bool:
        speakers = (quest.get("starters") or {}).get("npc", []) + (quest.get("enders") or {}).get("npc", [])
        return quest.get("zone") == area or any((qdb_npcs.get(str(n)) or {}).get("zone") == area for n in speakers)

    held = registry_quests(zones_dir)
    selected = sorted(int(qid) for qid, quest in (qdb.get("quests") or {}).items() if area is None or of_area(quest))
    absent = [qid for qid in selected if qid not in held]
    horde = [qid for qid in absent if qdb["quests"][str(qid)].get("side") == "horde"]
    never = [qid for qid in absent if qid not in horde and NOT_IN_GAME.search(qdb["quests"][str(qid)].get("name") or "")]
    report: dict = {"area": area, "selected": len(selected),
                    "held": collections.Counter(held[qid] for qid in selected if qid in held),
                    "horde": horde, "not_in_game": never, "added": [], "npcs_added": [], "not_in_questiedb": []}
    add_quests([qid for qid in absent if qid not in horde and qid not in never], {}, qdb, zones_dir, dry_run, report)
    report["held"] = dict(report["held"])
    return report


def add_area(area: int, qdb: dict, zones_dir: Path | None = None, dry_run: bool = False) -> dict:
    return add_missing(qdb, zones_dir, dry_run, area=area)


def area_summary(report: dict) -> list[str]:
    held = sum(report["held"].values())
    scope = f"zone {report['area']}" if report["area"] is not None else "all zones"
    lines = [f"{scope}: {report['selected']} QuestieDB quests, {held} already in the registries, "
             f"{len(report['horde'])} Horde quests left out, {len(report['not_in_game'])} never in game (<NYI>…)"]
    if report["area"] is not None:
        lines += [f"  held in {zone}: {n}" for zone, n in sorted(report["held"].items(), key=lambda kv: -kv[1])]
    lines.append(f"added (incomplete, no description or completion text): {len(report['added'])}")
    lines += [f"  {zone}: {n}" for zone, n in collections.Counter(r["zone"] for r in report["added"]).most_common()]
    lines.append(f"speaker NPCs added: {len(report['npcs_added'])}")
    return lines


def import_captures(captures: dict, zones_dir: Path | None = None, dry_run: bool = False,
                    questiedb: dict | None = None) -> dict:
    zones_dir = zones_dir or storage.ZONES_DIR
    by_quest = collections.defaultdict(list)
    wanted = latest(captures)
    for (qid, kind), cap in wanted.items():
        by_quest[qid].append((kind, cap))
    report: dict = {"captures": len(wanted), "matched": 0, "unknown": [], "filled": [], "differs": [],
                    "speakers": [], "zones": collections.Counter(), "added": [], "npcs_added": [],
                    "not_in_questiedb": []}
    seen: set[int] = set()
    for path in sorted(zones_dir.glob("**/quests.json")):
        data = storage.read_json(path) or {}
        key = str(path.parent.relative_to(zones_dir))
        changed = False
        for qid_str, record in (data.get("quests") or {}).items():
            qid = int(qid_str)
            if qid not in by_quest:
                continue
            seen.add(qid)
            for kind, cap in sorted(by_quest[qid], key=lambda kc: kc[0] != "detail"):
                report["matched"] += 1
                before = repr(record)
                result = apply(record, kind, cap)
                changed |= repr(record) != before
                row = {"quest": qid, "kind": kind, "zone": key, "title": record.get("name")}
                if result["filled"]:
                    report["filled"].append({**row, "fields": result["filled"]})
                    report["zones"][key] += 1
                for field, score in result["differs"]:
                    report["differs"].append({**row, "field": field, "score": score})
                if result["speaker"]:
                    report["speakers"].append({**row, "npc": result["speaker"]})
        if changed and not dry_run:
            storage.write_json(path, data)
    report["unknown"] = sorted(qid for qid in by_quest if qid not in seen)
    report["zones"] = dict(report["zones"])
    if report["unknown"] and questiedb:
        add_unknown(by_quest, questiedb, zones_dir, dry_run, report)
    return report


def summary(report: dict) -> list[str]:
    lines = [f"{report['captures']} captured texts, {report['matched']} of quests in the registries, "
             f"{len(report['unknown'])} quests no registry holds"]
    kinds = collections.Counter(r["kind"] for r in report["filled"])
    lines.append(f"filled: {len(report['filled'])} texts (start {kinds['detail']}, end {kinds['complete']})")
    lines += [f"  {zone}: {n}" for zone, n in sorted(report["zones"].items(), key=lambda kv: -kv[1])]
    if report["speakers"]:
        lines.append(f"speaker NPC taken from the capture: {len(report['speakers'])}")
        lines += [f"  {r['quest']} {r['kind']} npc {r['npc']} ({r['zone']})" for r in report["speakers"]]
    lines.append(f"differs from the registry (kept, human decision): {len(report['differs'])}")
    lines += [f"  {r['quest']} {r['kind']} {r['field']} {r['score']:.2f} {r['title']} ({r['zone']})"
              for r in report["differs"]]
    if report["added"]:
        lines.append(f"added from captures (capture_only, facts from QuestieDB): {len(report['added'])}")
        lines += [f"  {zone}: {n}" for zone, n in collections.Counter(r["zone"] for r in report["added"]).most_common()]
        lines.append(f"speaker NPCs added: {len(report['npcs_added'])}")
    if report["not_in_questiedb"]:
        lines.append(f"quests no registry holds, unknown to QuestieDB (left out): {report['not_in_questiedb']}")
    elif report["unknown"] and not report["added"]:
        lines.append(f"quests no registry holds (no QuestieDB export: node tools/questiedb.ts): {report['unknown']}")
    return lines
