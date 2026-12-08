// The QuestieDB addon installed in the game (Questie's database, Forever flavor) as JSON, for the pipeline.
//
// QuestieDB keeps its data in its own TOC file ("baked" mode): one `## X-<Type>-<id>-<field>` line per value, CBOR in
// base64; the ID lists and the localization columns are zlib-compressed CBOR, split in numbered parts behind a `~N~`
// header (its src/read/baked.lua and src/l10n/overlay.lua; only the layout was read, nothing copied). Licence: GPL-3.0
// for its listed contributors, Questie's licensing for the rest (its LICENSE.md): personal use, the export stays in
// .data/ (never committed, never shipped), like the Forever Database (CLAUDE.md §3).
//
// Kept: quests (English name, French name and objectives, givers and enders, levels, side from the race mask, zone
// or quest sort, class mask) and NPCs (English and French name, French title, zone, quests started and ended). No
// quest description or completion text: QuestieDB has none.
//
//   node tools/questiedb.ts [--addon DIR] [--out FILE]
//   default addon: the game's AddOns/QuestieDB; default out: .data/questiedb/forever.json
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { inflateSync } from "node:zlib";

const ROOT = resolve(import.meta.dirname, "..");
const GAME_ADDONS = "/Volumes/Games/Battle.net/World of Warcraft/_forever_/Interface/AddOns";
const args = process.argv.slice(2);
const option = (name: string, fallback: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : fallback;
};
const ADDON = resolve(option("--addon", join(GAME_ADDONS, "QuestieDB")));
const OUT = resolve(option("--out", join(ROOT, ".data", "questiedb", "forever.json")));

// --- the TOC metadata store

const store = new Map<string, string>();
const tocText = readFileSync(join(ADDON, "QuestieDB_Forever.toc"), "utf8");
for (const line of tocText.split(/\r?\n/)) {
  const m = /^## ([^:]+): ?(.*)$/.exec(line);
  if (m) store.set(m[1], m[2]);
}

function stored(key: string): string | undefined {
  const value = store.get(key);
  const chunks = value && /^~(\d+)~$/.exec(value);
  if (!chunks) return value;
  const parts: string[] = [];
  for (let i = 1; i <= Number(chunks[1]); i++) {
    const part = store.get(`${key}-${i}`);
    if (part === undefined) throw new Error(`QuestieDB: ${key} declares ${chunks[1]} parts, part ${i} is missing`);
    parts.push(part);
  }
  return parts.join("");
}

// --- a small CBOR reader (RFC 8949: the types C_EncodingUtil writes)

const BREAK = Symbol("break");

function cbor(buf: Buffer): unknown {
  let p = 0;
  const length = (ai: number): number => {
    if (ai < 24) return ai;
    if (ai === 24) return buf[p++];
    if (ai === 25) { p += 2; return buf.readUInt16BE(p - 2); }
    if (ai === 26) { p += 4; return buf.readUInt32BE(p - 4); }
    if (ai === 27) { p += 8; return Number(buf.readBigUInt64BE(p - 8)); }
    if (ai === 31) return -1; // indefinite
    throw new Error(`CBOR: bad length ${ai} at ${p}`);
  };
  const half = (h: number) => {
    const sign = h & 0x8000 ? -1 : 1, exp = (h >> 10) & 31, frac = h & 1023;
    if (exp === 0) return sign * frac * 2 ** -24;
    if (exp === 31) return frac ? NaN : sign * Infinity;
    return sign * (1 + frac / 1024) * 2 ** (exp - 15);
  };
  const item = (): unknown => {
    const initial = buf[p++], major = initial >> 5, ai = initial & 31;
    if (major === 7) {
      if (ai === 20) return false;
      if (ai === 21) return true;
      if (ai === 25) { p += 2; return half(buf.readUInt16BE(p - 2)); }
      if (ai === 26) { p += 4; return buf.readFloatBE(p - 4); }
      if (ai === 27) { p += 8; return buf.readDoubleBE(p - 8); }
      if (ai === 31) return BREAK;
      return null; // null, undefined, simple values
    }
    const n = length(ai);
    if (major === 0) return n;
    if (major === 1) return -1 - n;
    if (major === 2 || major === 3) {
      if (n >= 0) { p += n; return buf.toString("utf8", p - n, p); }
      let s = "";
      for (let x = item(); x !== BREAK; x = item()) s += x as string;
      return s;
    }
    if (major === 4) {
      const list: unknown[] = [];
      if (n >= 0) for (let i = 0; i < n; i++) list.push(item());
      else for (let x = item(); x !== BREAK; x = item()) list.push(x);
      return list;
    }
    if (major === 5) {
      const map: Record<string, unknown> = {};
      for (let i = 0; n < 0 || i < n; i++) {
        const key = item();
        if (key === BREAK) break;
        map[String(key)] = item();
      }
      return map;
    }
    return item(); // major 6: a tag, its value
  };
  return item();
}

const b64 = (s: string) => Buffer.from(s, "base64");
const decode = (key: string) => {
  const value = stored(key);
  return value === undefined ? undefined : cbor(b64(value));
};
const decodeBlock = (key: string) => {
  const value = stored(key);
  return value === undefined ? undefined : cbor(inflateSync(b64(value)));
};

// --- entities

type Row = Record<string, any>;

function entity(type: "Quest" | "Npc", tableFields: number[]) {
  const ids = decodeBlock(`X-${type}-IDS`) as number[] | undefined;
  if (!ids) throw new Error(`QuestieDB: no X-${type}-IDS in the TOC`);
  const rows = new Map<number, Row>();
  for (const id of ids) {
    const row: Row = { ...((decode(`X-${type}-${id}-S`) as Row) ?? {}) };
    for (const field of tableFields) {
      const value = decode(`X-${type}-${id}-${field}`);
      if (value !== undefined) row[field] = value;
    }
    rows.set(id, row);
  }
  // French columns, aligned with the ascending ID list (src/l10n/overlay.lua)
  const fr = (decodeBlock(`X-l10n-frFR-${type}`) as unknown[][] | undefined) ?? [];
  return { ids, rows, fr };
}

// Quest fields (src/meta/questMeta.lua): 1 name, 2 startedBy, 3 finishedBy, 4 requiredLevel, 5 questLevel,
// 6 requiredRaces, 7 requiredClasses, 8 objectivesText, 17 zoneOrSort. French columns: name, objectivesText.
const quests = entity("Quest", [2, 3, 8]);
// NPC fields (src/meta/npcMeta.lua): 1 name, 9 zoneID, 10 questStarts, 11 questEnds, 13 friendlyToFaction,
// 14 subName. French columns: name, subName (a map: sparse).
const npcs = entity("Npc", [10, 11]);

const ALLIANCE = 1 | 4 | 8 | 64, HORDE = 2 | 16 | 32 | 128; // human dwarf night-elf gnome / orc undead tauren troll
function side(races: number | undefined): string {
  const mask = (races ?? 0) % 2 ** 32; // the stored mask may carry a flag above the 32 race bits
  const alliance = (mask & ALLIANCE) !== 0, horde = (mask & HORDE) !== 0;
  if (mask === 0 || (alliance && horde)) return "both";
  return alliance ? "alliance" : horde ? "horde" : "unknown";
}
const ids = (list: unknown) => (Array.isArray(list) ? (list as number[]) : []);
const at = (column: unknown, index: number, id: number) =>
  Array.isArray(column) ? column[index] : (column as Record<string, unknown> | undefined)?.[id];

const outQuests: Record<number, unknown> = {};
quests.ids.forEach((id, index) => {
  const row = quests.rows.get(id)!;
  const objectivesFr = at(quests.fr[1], index, id);
  outQuests[id] = {
    name: row[1] ?? null,
    name_fr: at(quests.fr[0], index, id) ?? null,
    objectives_fr: Array.isArray(objectivesFr) && objectivesFr.length ? objectivesFr : null,
    objectives: Array.isArray(row[8]) && row[8].length ? row[8] : null,
    starters: { npc: ids(row[2]?.[0]), object: ids(row[2]?.[1]), item: ids(row[2]?.[2]) },
    enders: { npc: ids(row[3]?.[0]), object: ids(row[3]?.[1]) },
    level: row[5] ?? null,
    reqlevel: row[4] ?? null,
    side: side(row[6]),
    classes: row[7] ?? 0,
    zone: row[17] ?? null, // AreaTable ID (> 0) or QuestSort ID (< 0)
  };
});
const outNpcs: Record<number, unknown> = {};
npcs.ids.forEach((id, index) => {
  const row = npcs.rows.get(id)!;
  outNpcs[id] = {
    name: row[1] ?? null,
    name_fr: at(npcs.fr[0], index, id) ?? null,
    title_fr: at(npcs.fr[1], index, id) ?? null,
    zone: row[9] ?? null,
    react: row[13] ?? null, // "A", "H", "AH"
    starts: ids(row[10]),
    ends: ids(row[11]),
  };
});

const meta = {
  addon: ADDON,
  version: store.get("Version") ?? null,
  commit: store.get("X-BUILD-COMMIT") ?? null,
  flavor: store.get("X-Flavor") ?? null,
  interface: store.get("Interface") ?? null,
  exported_at: new Date().toISOString(),
  counts: { quests: quests.ids.length, npcs: npcs.ids.length },
};
mkdirSync(dirname(OUT), { recursive: true });
writeFileSync(OUT, JSON.stringify({ meta, quests: outQuests, npcs: outNpcs }));
console.log(`QuestieDB ${meta.version} (${meta.commit?.slice(0, 7)}): ${meta.counts.quests} quests, ` +
  `${meta.counts.npcs} NPCs -> ${OUT}`);
