/* Hero grid model for the D2PFX browser.
 *
 * Hero association is computed client-side from the catalog's own data, the same way D2MM does
 * it: mod names are matched against the catalog's HEROES_LIST (from constants.json) with a
 * boundary-aware, separator-tolerant regex (apostrophes are stripped first), longest hero name
 * first, so "Shadow Fiend" beats "Viper" in "Shadow Fiend King of Vipers" and "anti-mage" ==
 * "Anti Mage" == "antimage".
 *
 * Attributes are a static table keyed by the letters-only hero name. The values come from
 * scripts/npc/heroes/npc_dota_hero_*.txt (AttributePrimary) and are stable: 127 entries,
 * str 36 / agi 34 / int 34 / universal 23.
 */

export type HeroAttr = "str" | "agi" | "int" | "all";
export type HeroColumn = HeroAttr | "other";

/** Letters-and-digits-only lowercase key, shared with hero_assets.py. */
export function heroKey(text: string): string {
  return String(text)
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");
}

/** Static primary-attribute table by letters-only hero name (game AttributePrimary). */
export const HERO_ATTRS: Record<string, HeroAttr> = {
  antimage: "agi",
  axe: "str",
  bane: "all",
  bloodseeker: "agi",
  crystalmaiden: "int",
  drowranger: "agi",
  earthshaker: "str",
  juggernaut: "agi",
  mirana: "agi",
  morphling: "agi",
  shadowfiend: "agi",
  phantomlancer: "agi",
  puck: "int",
  pudge: "str",
  razor: "agi",
  sandking: "all",
  stormspirit: "int",
  sven: "str",
  tiny: "str",
  vengefulspirit: "agi",
  windranger: "all",
  zeus: "int",
  kunkka: "str",
  lina: "int",
  lion: "int",
  shadowshaman: "int",
  slardar: "str",
  tidehunter: "str",
  witchdoctor: "int",
  lich: "int",
  riki: "agi",
  enigma: "all",
  tinker: "int",
  sniper: "agi",
  necrophos: "int",
  warlock: "int",
  beastmaster: "all",
  queenofpain: "int",
  venomancer: "all",
  facelessvoid: "agi",
  wraithking: "str",
  deathprophet: "all",
  phantomassassin: "agi",
  pugna: "int",
  templarassassin: "agi",
  viper: "agi",
  luna: "agi",
  dragonknight: "str",
  dazzle: "all",
  clockwerk: "str",
  leshrac: "int",
  naturesprophet: "all",
  lifestealer: "str",
  darkseer: "int",
  clinkz: "agi",
  omniknight: "str",
  enchantress: "int",
  huskar: "str",
  nightstalker: "str",
  broodmother: "agi",
  bountyhunter: "agi",
  weaver: "agi",
  jakiro: "int",
  batrider: "all",
  chen: "int",
  spectre: "agi",
  ancientapparition: "int",
  doom: "str",
  ursa: "agi",
  spiritbreaker: "str",
  gyrocopter: "agi",
  alchemist: "str",
  invoker: "int",
  silencer: "int",
  outworlddestroyer: "int",
  lycan: "str",
  brewmaster: "all",
  shadowdemon: "int",
  lonedruid: "agi",
  chaosknight: "str",
  meepo: "all",
  treantprotector: "str",
  ogremagi: "str",
  undying: "str",
  rubick: "int",
  disruptor: "int",
  nyxassassin: "all",
  nagasiren: "agi",
  keeperofthelight: "int",
  io: "all",
  visage: "all",
  slark: "agi",
  medusa: "agi",
  trollwarlord: "agi",
  centaur: "str",
  magnus: "all",
  timbersaw: "str",
  bristleback: "str",
  tusk: "str",
  skywrathmage: "int",
  abaddon: "all",
  eldertitan: "str",
  legioncommander: "str",
  techies: "all",
  emberspirit: "agi",
  earthspirit: "str",
  underlord: "str",
  terrorblade: "agi",
  phoenix: "str",
  oracle: "int",
  winterwyvern: "int",
  arcwarden: "all",
  monkeyking: "agi",
  darkwillow: "int",
  pangolier: "all",
  grimstroke: "int",
  hoodwink: "agi",
  voidspirit: "all",
  snapfire: "all",
  mars: "str",
  dawnbreaker: "str",
  marci: "all",
  primalbeast: "str",
  muerta: "int",
  ringmaster: "int",
  kez: "agi",
  largo: "str",
};

/** Canonical hero display names (fallback when the catalog's HEROES_LIST is unavailable). */
export const STATIC_HERO_NAMES: string[] = [
  "Anti-Mage",
  "Axe",
  "Bane",
  "Bloodseeker",
  "Crystal Maiden",
  "Drow Ranger",
  "Earthshaker",
  "Juggernaut",
  "Mirana",
  "Morphling",
  "Shadow Fiend",
  "Phantom Lancer",
  "Puck",
  "Pudge",
  "Razor",
  "Sand King",
  "Storm Spirit",
  "Sven",
  "Tiny",
  "Vengeful Spirit",
  "Windranger",
  "Zeus",
  "Kunkka",
  "Lina",
  "Lion",
  "Shadow Shaman",
  "Slardar",
  "Tidehunter",
  "Witch Doctor",
  "Lich",
  "Riki",
  "Enigma",
  "Tinker",
  "Sniper",
  "Necrophos",
  "Warlock",
  "Beastmaster",
  "Queen of Pain",
  "Venomancer",
  "Faceless Void",
  "Wraith King",
  "Death Prophet",
  "Phantom Assassin",
  "Pugna",
  "Templar Assassin",
  "Viper",
  "Luna",
  "Dragon Knight",
  "Dazzle",
  "Clockwerk",
  "Leshrac",
  "Natures Prophet",
  "Lifestealer",
  "Dark Seer",
  "Clinkz",
  "Omniknight",
  "Enchantress",
  "Huskar",
  "Night Stalker",
  "Broodmother",
  "Bounty Hunter",
  "Weaver",
  "Jakiro",
  "Batrider",
  "Chen",
  "Spectre",
  "Ancient Apparition",
  "Doom",
  "Ursa",
  "Spirit Breaker",
  "Gyrocopter",
  "Alchemist",
  "Invoker",
  "Silencer",
  "Outworld Destroyer",
  "Lycan",
  "Brewmaster",
  "Shadow Demon",
  "Lone Druid",
  "Chaos Knight",
  "Meepo",
  "Treant Protector",
  "Ogre Magi",
  "Undying",
  "Rubick",
  "Disruptor",
  "Nyx Assassin",
  "Naga Siren",
  "Keeper of the Light",
  "Io",
  "Visage",
  "Slark",
  "Medusa",
  "Troll Warlord",
  "Centaur",
  "Magnus",
  "Timbersaw",
  "Bristleback",
  "Tusk",
  "Skywrath Mage",
  "Abaddon",
  "Elder Titan",
  "Legion Commander",
  "Techies",
  "Ember Spirit",
  "Earth Spirit",
  "Underlord",
  "Terrorblade",
  "Phoenix",
  "Oracle",
  "Winter Wyvern",
  "Arc Warden",
  "Monkey King",
  "Dark Willow",
  "Pangolier",
  "Grimstroke",
  "Hoodwink",
  "Void Spirit",
  "Snapfire",
  "Mars",
  "Dawnbreaker",
  "Marci",
  "Primal Beast",
  "Muerta",
  "Ringmaster",
  "Kez",
  "Largo",
];

export const ATTRIBUTE_ORDER: HeroAttr[] = ["str", "agi", "int", "all"];

/** Hero attr for a letters-only key, or "other" when unknown. */
export function attrOfKey(key: string): HeroColumn {
  return HERO_ATTRS[key] ?? "other";
}

const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

interface HeroMatcher {
  name: string;
  key: string;
  re: RegExp;
}

let _matchers: HeroMatcher[] = [];
let _matcherNames: string[] = [];

/** Prepared boundary-aware matchers for the given hero list (longest first). Rebuilt when the list changes. */
export function heroMatchers(names: string[]): HeroMatcher[] {
  const source = names && names.length ? names : STATIC_HERO_NAMES;
  if (_matchers.length && _matcherNames.length === source.length && _matcherNames.every((n, i) => n === source[i])) {
    return _matchers;
  }
  _matchers = source
    .map((name) => {
      const words = String(name)
        .toLowerCase()
        .split(/[^a-z0-9]+/)
        .filter(Boolean);
      const key = words.join("");
      const body = words.map(escapeRe).join("[^a-z0-9]*");
      return { name, key, re: new RegExp(`(^|[^a-z0-9])${body}(?=[^a-z0-9]|$)`, "i") };
    })
    .sort((a, b) => b.key.length - a.key.length);
  _matcherNames = source.slice();
  return _matchers;
}

const clean = (text: string) => String(text).toLowerCase().replace(/[’']/g, "");

/** The hero a mod name belongs to, or "" when none. */
export function heroOf(modName: string, names: string[]): string {
  const text = clean(modName);
  for (const p of heroMatchers(names)) {
    if (p.re.test(text)) return p.name;
  }
  return "";
}

/** Sidebar sections for the catalog rail, in display order. Unknown categories land in "other". */
export const RAIL_SECTIONS: Array<{ id: string; nameKey: string; ids: string[] }> = [
  { id: "heroes", nameKey: "section_heroes", ids: ["heroes", "hero-items", "herofx", "hero-sounds"] },
  {
    id: "world",
    nameKey: "section_world",
    ids: [
      "terrains",
      "trees",
      "river",
      "creeps",
      "neutral-creeps",
      "towers",
      "roshan",
      "ancient",
      "tormentor",
      "wards",
      "couriers",
      "pedestal",
      "creep-deny",
    ],
  },
  {
    id: "effects",
    nameKey: "section_effects",
    ids: ["shaders", "ti-bp-effects", "item-effects", "ranged-attack", "high-five"],
  },
  {
    id: "interface",
    nameKey: "section_interface",
    ids: [
      "backgrounds",
      "huds",
      "parts",
      "emblems",
      "versus-screens",
      "item-icons",
      "hero-icons",
      "ranks",
      "pings",
      "cursors",
      "fonts",
    ],
  },
  { id: "sound", nameKey: "section_sound", ids: ["announcers", "mega-kill", "music", "sounds"] },
  {
    id: "other",
    nameKey: "section_other",
    ids: ["packs", "optimization", "other", "tools", "guides", "sites"],
  },
];
