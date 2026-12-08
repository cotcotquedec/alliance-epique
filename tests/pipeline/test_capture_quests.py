import json

from pipeline import capture_quests


def _cap(**over):
    cap = {"questID": 7, "title": "Une quête", "text": "Merci, Lira. Repos, guerrier.\n\nUn guerrier sans égal.",
           "objectives": "Tuer 5 loups.", "giverID": 42, "giverName": "Bob", "giverType": "Creature",
           "playerName": "Lira", "playerClass": "Guerrier", "playerRace": "Humain", "playerSex": 2,
           "lastSeen": 10, "client": "1.60.1.70862"}
    cap.update(over)
    return cap


def _record(**over):
    record = {"id": 7, "name": None, "description": None, "objectives": None, "completion": None, "starters": [],
              "enders": [], "capture": None, "source": {"texts": {}, "origins": {}}}
    record.update(over)
    return record


def test_impersonal_name_and_addressed_class_only():
    text = capture_quests.impersonal(_cap()["text"], _cap())
    assert text == "Merci, <nom>. Repos, <classe>.\n\nUn guerrier sans égal."


def test_impersonal_name_is_a_whole_word():
    assert capture_quests.impersonal("Merci, Lirabelle.", _cap()) == "Merci, Lirabelle."


def test_fills_missing_texts_and_speaker():
    record = _record()
    result = capture_quests.apply(record, "detail", _cap())
    assert sorted(result["filled"]) == ["description", "name", "objectives"]
    assert record["source"]["texts"]["description"] == "capture"
    assert record["source"]["origins"]["description"] == "capture"
    assert record["starters"] == [{"type": "npc", "id": 42, "name": "Bob"}]
    assert record["missing"] == [] and record["status"] == "complete"
    assert "Lira" not in json.dumps(record["capture"])


def test_never_replaces_an_existing_text_but_lists_it():
    record = _record(name="Une quête", description="Un tout autre texte, rien à voir.", objectives="Tuer 5 loups.",
                     starters=[{"type": "npc", "id": 1, "name": "Alice"}],
                     source={"texts": {"description": "foreverdb"}, "origins": {}})
    result = capture_quests.apply(record, "detail", _cap())
    assert result["filled"] == []
    assert [f for f, _ in result["differs"]] == ["description"]
    assert record["description"] == "Un tout autre texte, rien à voir."
    assert record["starters"][0]["id"] == 1


def test_player_giver_name_is_never_kept():
    record = _record()
    capture_quests.apply(record, "detail", _cap(giverType="Player", giverName="Lira", giverID=None))
    assert "Lira" not in json.dumps(record, ensure_ascii=False)
    assert record["starters"] == []


def test_object_giver_is_not_taken():
    record = _record()
    capture_quests.apply(record, "detail", _cap(giverType="GameObject"))
    assert record["starters"] == []


def test_latest_capture_wins(tmp_path):
    zone = tmp_path / "g" / "c"
    zone.mkdir(parents=True)
    (zone / "quests.json").write_text(json.dumps({"quests": {"7": _record()}}), encoding="utf-8")
    caps = {"quests": {"7": [_cap(text="Ancien texte.", lastSeen=1), _cap(text="Nouveau texte.", lastSeen=5)]},
            "completions": {"7": _cap(text="Fini !", enderID=43, enderName="Carl", enderType="Creature")}}
    report = capture_quests.import_captures(caps, tmp_path)
    saved = json.loads((zone / "quests.json").read_text(encoding="utf-8"))["quests"]["7"]
    assert saved["description"] == "Nouveau texte."
    assert saved["completion"] == "Fini !"
    assert saved["enders"][0]["id"] == 43
    assert len(report["filled"]) == 2 and report["unknown"] == []


def test_client_cache_fills_missing_texts_only(tmp_path):
    from pipeline import client_cache
    zone = tmp_path / "g" / "c"
    zone.mkdir(parents=True)
    kept = _record(id=8, description="Texte de la base.", source={"texts": {"description": "foreverdb"}, "origins": {}})
    (zone / "quests.json").write_text(json.dumps({"quests": {"7": _record(), "8": kept}}), encoding="utf-8")
    texts = {7: {"name": "Une quête", "description": "Bonjour $N.$B$BMerci.", "objectives": "Tuer 5 loups."},
             8: {"name": None, "description": "Un tout autre texte, sans rapport.", "objectives": None},
             9: {"name": "Ailleurs", "description": "x", "objectives": None}}
    report = client_cache.import_cache(texts, 70938, tmp_path)
    saved = json.loads((zone / "quests.json").read_text(encoding="utf-8"))["quests"]
    assert saved["7"]["description"] == "Bonjour $N.$B$BMerci."  # converted by read(), not here
    assert saved["7"]["source"]["origins"]["description"] == "client_cache"
    assert saved["7"]["source"]["client_cache"] == 70938
    assert saved["8"]["description"] == "Texte de la base."
    assert [r["field"] for r in report["differs"]] == ["description"]
    assert report["unknown"] == [9]


def test_client_cache_unconfirmed_needs_the_registry_title(tmp_path):
    from pipeline import client_cache
    zone = tmp_path / "g" / "c"
    zone.mkdir(parents=True)
    quests = {"7": _record(), "8": _record(id=8, name="Autre titre")}
    (zone / "quests.json").write_text(json.dumps({"quests": quests}), encoding="utf-8")
    texts = {7: {"name": "Une quête", "description": "Texte.", "objectives": None, "confirmed": False},
             8: {"name": "Pas le même", "description": "Texte.", "objectives": None, "confirmed": False}}
    report = client_cache.import_cache(texts, 1, tmp_path)
    assert [r["quest"] for r in report["filled"]] == [7]
    assert [r["quest"] for r in report["skipped"]] == [8]


def test_wowdata_read_and_import(tmp_path):
    import sqlite3
    from pipeline import client_cache, wowdata
    db = tmp_path / "forever.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE meta (key TEXT, value TEXT)")
    con.execute("INSERT INTO meta VALUES ('tag', 'db-test')")
    con.execute("CREATE TABLE quest_text (quest_id INT, locale TEXT, field TEXT, text TEXT, source TEXT)")
    con.executemany("INSERT INTO quest_text VALUES (?, ?, ?, ?, 'wowhead')", [
        (7, "frFR", "details", "Salut $N.$B$BÀ vous, $gmon frère:ma sœur;.", ), (7, "frFR", "reward", "Bravo !"),
        (7, "frFR", "objectives", "Parler à [Old Man]."), (7, "enUS", "details", "Hello."),
        (8, "frFR", "details", "Pour la Horde, ce texte.")])
    con.commit()
    con.close()
    tag, texts = wowdata.read(db)
    assert tag == "db-test"
    assert texts[7] == {"description": "Salut <nom>.\n\nÀ vous, <mon frère/ma sœur>.", "completion": "Bravo !"}
    zone = tmp_path / "g" / "c"
    zone.mkdir(parents=True)
    (zone / "quests.json").write_text(json.dumps({"quests": {"7": _record(), "8": _record(id=8, side="horde")}}),
                                      encoding="utf-8")
    report = client_cache.import_cache(texts, tag, tmp_path, channel="wowdata", exclude_side="horde")
    saved = json.loads((zone / "quests.json").read_text(encoding="utf-8"))["quests"]
    assert saved["7"]["completion"] == "Bravo !" and saved["7"]["source"]["origins"]["completion"] == "wowdata"
    assert saved["7"]["source"]["wowdata"] == "db-test"
    assert saved["8"]["description"] is None
    assert [r["quest"] for r in report["filled"]] == [7]


def _qdb():
    return {"meta": {"version": "1.1.11", "commit": "3544060abc"},
            "quests": {"900": {"name": "New", "name_fr": "Nouvelle", "starters": {"npc": [42], "object": [], "item": []},
                               "enders": {"npc": [43], "object": []}, "level": 38, "reqlevel": 36,
                               "side": "alliance", "zone": 5001},
                       "901": {"name": "Lost", "starters": {"npc": [], "object": [], "item": [77]},
                               "enders": {"npc": [], "object": []}, "side": "both", "zone": None}},
            "npcs": {"42": {"name": "Bob", "name_fr": "Bob", "title_fr": "Fermier", "react": "A", "starts": [900],
                            "ends": []},
                     "43": {"name": "Ann", "name_fr": "Anne", "react": "A", "starts": [], "ends": [900]}}}


def _setup_unknown(tmp_path, monkeypatch):
    from pipeline import storage
    from pipeline.foreverdb import importer
    data = tmp_path / "data"
    (data / "zones").mkdir(parents=True)
    (data / "zones.json").write_text(json.dumps({"zones": {
        "eastern-kingdoms/riverglades": {"id": 16591, "name": "Rives Claires"},
        "uncategorized": {"id": 0, "name": "Sans catégorie"}}}), encoding="utf-8")
    db = tmp_path / "db"
    db.mkdir()
    (db / "zones.json").write_text(json.dumps({"zones": {"5001": {"name": "Sub", "parent": 16591}}}), encoding="utf-8")
    monkeypatch.setattr(storage, "DATA_DIR", data)
    monkeypatch.setattr(importer, "DATA_DIR", db)
    return data / "zones"


def test_unknown_captured_quest_added_capture_only(tmp_path, monkeypatch):
    zones = _setup_unknown(tmp_path, monkeypatch)
    caps = {"quests": {"900": _cap(questID=900, npcSex=3)},
            "completions": {"900": {"questID": 900, "text": "Bien joué.", "enderID": 43, "enderName": "Anne",
                                    "enderType": "Creature", "npcSex": 3, "playerName": "Lira", "lastSeen": 11}},
            }
    report = capture_quests.import_captures(caps, zones, questiedb=_qdb())
    assert [r["quest"] for r in report["added"]] == [900]
    quests = json.loads((zones / "eastern-kingdoms/riverglades/quests.json").read_text(encoding="utf-8"))["quests"]
    record = quests["900"]
    assert record["status"] == "capture_only" and record["side"] == "alliance" and record["level"] == 38
    assert record["name"] == "Une quête" and record["completion"] == "Bien joué."
    assert [s["id"] for s in record["starters"]] == [42] and [s["id"] for s in record["enders"]] == [43]
    assert record["source"]["questiedb"] == "questiedb 1.1.11 3544060"
    assert "Lira" not in json.dumps(quests, ensure_ascii=False)
    npcs = json.loads((zones / "eastern-kingdoms/riverglades/npcs.json").read_text(encoding="utf-8"))["npcs"]
    assert npcs["42"]["name"] == "Bob" and npcs["42"]["title"] == "Fermier" and npcs["42"]["sex"]["value"] == "female"
    assert npcs["43"]["name"] == "Anne" and npcs["43"]["react"] == {"alliance": 1, "horde": None}
    # a second run finds it in the registry: still capture_only, nothing added
    again = capture_quests.import_captures(caps, zones, questiedb=_qdb())
    assert again["added"] == [] and again["unknown"] == []
    quests = json.loads((zones / "eastern-kingdoms/riverglades/quests.json").read_text(encoding="utf-8"))["quests"]
    assert quests["900"]["status"] == "capture_only"


def test_unknown_quest_without_questiedb_is_only_listed(tmp_path, monkeypatch):
    zones = _setup_unknown(tmp_path, monkeypatch)
    caps = {"quests": {"902": _cap(questID=902)}}
    report = capture_quests.import_captures(caps, zones, questiedb=_qdb())
    assert report["added"] == [] and report["not_in_questiedb"] == [902]
    assert not list(zones.glob("**/quests.json"))
    report = capture_quests.import_captures(caps, zones, questiedb=None)
    assert report["unknown"] == [902] and report["added"] == []


def test_category_of_follows_the_parent_chain():
    catalog = {"zones": {"a/b": {"id": 10}, "classes/priest": {"id": -262}}}
    assert capture_quests.category_of(10, catalog) == "a/b"
    assert capture_quests.category_of(-262, catalog) == "classes/priest"
    assert capture_quests.category_of(11, catalog, {"11": {"parent": 10}}) == "a/b"
    assert capture_quests.category_of(12, catalog) == "uncategorized"
    assert capture_quests.category_of(None, catalog) == "uncategorized"


def test_turn_in_only_capture_takes_its_title_then_questiedb(tmp_path, monkeypatch):
    zones = _setup_unknown(tmp_path, monkeypatch)
    qdb = _qdb()
    qdb["quests"]["900"]["objectives_fr"] = ["Parler à Anne."]
    caps = {"completions": {"900": {"questID": 900, "title": "Titre vu", "text": "Bien joué.", "enderID": 43,
                                    "enderName": "Anne", "enderType": "Creature", "lastSeen": 11}}}
    capture_quests.import_captures(caps, zones, questiedb=qdb)
    path = zones / "eastern-kingdoms/riverglades/quests.json"
    record = json.loads(path.read_text(encoding="utf-8"))["quests"]["900"]
    assert record["name"] == "Titre vu" and record["objectives"] == "Parler à Anne."
    assert record["source"]["texts"] == {"name": "capture", "objectives": "questiedb", "completion": "capture"}
    assert record["missing"] == ["description"]
    # the start capture comes later: it replaces QuestieDB's objectives, fills the description
    caps["quests"] = {"900": _cap(questID=900, objectives="Parler à Anne, vite.")}
    capture_quests.import_captures(caps, zones, questiedb=qdb)
    record = json.loads(path.read_text(encoding="utf-8"))["quests"]["900"]
    assert record["objectives"] == "Parler à Anne, vite." and record["source"]["texts"]["objectives"] == "capture"
    assert record["missing"] == [] and record["status"] == "capture_only"


def _area_qdb():
    qdb = _qdb()
    npcs = qdb["npcs"]
    npcs["42"]["zone"] = 16591
    npcs["43"]["zone"] = 16591
    npcs["50"] = {"name": "Orc", "name_fr": "Orc", "react": "H", "zone": 16591, "starts": [902], "ends": [902]}
    qdb["quests"]["901"]["zone"] = 16591
    qdb["quests"]["902"] = {"name": "Horde", "name_fr": "Horde", "objectives_fr": ["Tuer."],
                            "starters": {"npc": [50], "object": [], "item": []}, "enders": {"npc": [50], "object": []},
                            "side": "horde", "zone": 16591}
    qdb["quests"]["903"] = {"name": "Unknown area", "name_fr": "Ailleurs", "objectives_fr": ["Aller.", "Revenir."],
                            "starters": {"npc": [43], "object": [], "item": []}, "enders": {"npc": [43], "object": []},
                            "level": 40, "side": "alliance", "zone": 99999}
    qdb["quests"]["900"]["objectives_fr"] = ["Parler à Anne."]
    return qdb


def test_area_quests_added_incomplete_without_text(tmp_path, monkeypatch):
    zones = _setup_unknown(tmp_path, monkeypatch)
    report = capture_quests.add_area(16591, _area_qdb(), zones)
    assert sorted(r["quest"] for r in report["added"]) == [900, 901, 903] and report["horde"] == [902]
    quests = json.loads((zones / "eastern-kingdoms/riverglades/quests.json").read_text(encoding="utf-8"))["quests"]
    record = quests["900"]  # zone 5001: a sub-zone of 16591 (parent chain)
    assert record["status"] == "incomplete" and record["name"] == "Nouvelle" and record["objectives"] == "Parler à Anne."
    assert record["description"] is None and record["missing"] == ["description", "completion"]
    assert record["source"]["texts"] == {"name": "questiedb", "objectives": "questiedb"}
    assert quests["903"]["objectives"] == "Aller.\nRevenir."  # zone unknown to the catalogue: its NPCs' zone
    npcs = json.loads((zones / "eastern-kingdoms/riverglades/npcs.json").read_text(encoding="utf-8"))["npcs"]
    assert sorted(npcs) == ["42", "43"] and npcs["42"]["sex"] is None
    # a second run adds nothing; a later capture fills the texts and replaces QuestieDB's
    assert capture_quests.add_area(16591, _area_qdb(), zones)["added"] == []
    capture_quests.import_captures({"quests": {"900": _cap(questID=900)}}, zones, questiedb=_area_qdb())
    record = json.loads((zones / "eastern-kingdoms/riverglades/quests.json").read_text(encoding="utf-8"))["quests"]["900"]
    assert record["name"] == "Une quête" and record["source"]["texts"]["name"] == "capture"
    assert record["description"] and record["status"] == "complete"


def test_all_missing_quests_skip_horde_and_never_in_game(tmp_path, monkeypatch):
    zones = _setup_unknown(tmp_path, monkeypatch)
    qdb = _area_qdb()
    qdb["quests"]["904"] = {"name": "<NYI> Old", "starters": {"npc": [], "object": [], "item": []},
                            "enders": {"npc": [], "object": []}, "side": "alliance", "zone": 16591}
    report = capture_quests.add_missing(qdb, zones)
    assert sorted(r["quest"] for r in report["added"]) == [900, 901, 903]
    assert report["horde"] == [902] and report["not_in_game"] == [904]


def test_game_texts_replace_questiedb_ones(tmp_path, monkeypatch):
    zones = _setup_unknown(tmp_path, monkeypatch)
    capture_quests.add_missing(_area_qdb(), zones)
    from pipeline import client_cache
    client_cache.import_cache({900: {"name": "Nouvelle quête", "description": "Va voir Anne.",
                                     "objectives": "Parlez à Anne."}}, 71309, zones)
    record = json.loads((zones / "eastern-kingdoms/riverglades/quests.json").read_text(encoding="utf-8"))["quests"]["900"]
    assert record["name"] == "Nouvelle quête" and record["objectives"] == "Parlez à Anne."
    assert record["source"]["texts"] == {"name": "client_cache", "objectives": "client_cache",
                                         "description": "client_cache"}
    assert record["status"] == "complete"
