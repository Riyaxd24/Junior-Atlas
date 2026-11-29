"""Static Minecraft-flavoured content for the RPG.

Everything in this module is original, data-only content: rarity tables, mob
definitions, loot tables, shop stock, quests and achievements.  Keeping the
content separate from :mod:`bot.services.rpg` means balance changes never need
a migration and the catalogue can be validated by fast unit tests without a
database.

The names use Minecraft terminology (emeralds, creepers, pickaxes) but the
descriptions, numbers and drop tables are this project's own design.  No
copyrighted artwork is used: every icon is an emoji.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence, TypeVar

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Rarities
# ---------------------------------------------------------------------------

# ``weight`` is the relative chance used by hunting and crate rolls.  It is not
# a probability; callers normalise by the sum of the weights in a table.
RARITIES: dict[str, dict[str, object]] = {
    "common": {"weight": 1000, "emoji": "⚪", "colour": 0x9AA0A6, "multiplier": 1.0},
    "uncommon": {"weight": 420, "emoji": "🟢", "colour": 0x43B581, "multiplier": 1.25},
    "rare": {"weight": 150, "emoji": "🔵", "colour": 0x3498DB, "multiplier": 1.75},
    "epic": {"weight": 45, "emoji": "🟣", "colour": 0x9B59B6, "multiplier": 2.5},
    "legendary": {"weight": 12, "emoji": "🟠", "colour": 0xE67E22, "multiplier": 4.0},
    "mythic": {"weight": 3, "emoji": "🔴", "colour": 0xE74C3C, "multiplier": 7.0},
}

RARITY_ORDER = tuple(RARITIES)

# ---------------------------------------------------------------------------
# Biomes and mobs
# ---------------------------------------------------------------------------

BIOMES: dict[str, dict[str, object]] = {
    "overworld": {
        "name": "Overworld",
        "emoji": "🌳",
        "description": "Rolling grass, quiet villages and the occasional creeper.",
    },
    "nether": {
        "name": "The Nether",
        "emoji": "🔥",
        "description": "A red cavern of lava, blaze and wither skeletons.",
    },
    "end": {
        "name": "The End",
        "emoji": "🌌",
        "description": "Void islands where endermen and the dragon wait.",
    },
}


@dataclass(frozen=True)
class Mob:
    key: str
    name: str
    emoji: str
    rarity: str
    hp: int
    attack: int
    defense: int
    xp: int
    biomes: tuple[str, ...]
    loot: tuple[tuple[str, int, int, int], ...] = field(default_factory=tuple)
    catchable: bool = True


def _mob(
    key: str,
    name: str,
    emoji: str,
    rarity: str,
    hp: int,
    attack: int,
    defense: int,
    xp: int,
    biomes: Sequence[str],
    loot: Iterable[tuple[str, int, int, int]] = (),
    *,
    catchable: bool = True,
) -> Mob:
    return Mob(
        key=key,
        name=name,
        emoji=emoji,
        rarity=rarity,
        hp=hp,
        attack=attack,
        defense=defense,
        xp=xp,
        biomes=tuple(biomes),
        loot=tuple(loot),
        catchable=catchable,
    )


# Loot tuple format: (item name, chance in percent, min quantity, max quantity)
MOBS: dict[str, Mob] = {
    # Overworld
    "pig": _mob("pig", "Pig", "🐷", "common", 60, 8, 3, 10, ("overworld",),
                (("Raw Porkchop", 80, 1, 3),)),
    "cow": _mob("cow", "Cow", "🐄", "common", 70, 9, 4, 12, ("overworld",),
                (("Raw Beef", 80, 1, 3), ("Leather", 50, 1, 2))),
    "sheep": _mob("sheep", "Sheep", "🐑", "common", 65, 8, 4, 10, ("overworld",),
                  (("Mutton", 70, 1, 2), ("Wool", 60, 1, 3))),
    "chicken": _mob("chicken", "Chicken", "🐔", "common", 45, 6, 2, 8, ("overworld",),
                    (("Raw Chicken", 80, 1, 2), ("Feather", 50, 1, 2))),
    "rabbit": _mob("rabbit", "Rabbit", "🐰", "uncommon", 40, 7, 2, 14, ("overworld",),
                   (("Rabbit Hide", 45, 1, 2), ("Rabbit's Foot", 18, 1, 1))),
    "wolf": _mob("wolf", "Wolf", "🐺", "uncommon", 85, 16, 6, 24, ("overworld",),
                 (("Bone", 60, 1, 3), ("Wolf Fang", 25, 1, 1))),
    "fox": _mob("fox", "Fox", "🦊", "uncommon", 70, 14, 5, 26, ("overworld",),
                (("Sweet Berries", 45, 1, 3),)),
    "panda": _mob("panda", "Panda", "🐼", "rare", 120, 18, 10, 40, ("overworld",),
                  (("Bamboo", 65, 2, 5),)),
    "polar_bear": _mob("polar_bear", "Polar Bear", "🐻‍❄️", "rare", 140, 22, 10, 48, ("overworld",),
                       (("Fish", 55, 1, 3), ("Snowball", 40, 2, 4))),
    "bee": _mob("bee", "Bee", "🐝", "uncommon", 45, 10, 3, 16, ("overworld",),
                (("Honeycomb", 35, 1, 1), ("Honey Bottle", 25, 1, 1))),
    "butterfly": _mob("butterfly", "Butterfly", "🦋", "common", 25, 3, 1, 6, ("overworld",)),
    "tropical_fish": _mob("tropical_fish", "Tropical Fish", "🐠", "common", 30, 4, 2, 8, ("overworld",)),
    "squid": _mob("squid", "Squid", "🐙", "common", 55, 5, 2, 12, ("overworld",),
                  (("Ink Sac", 60, 1, 3),)),
    "turtle": _mob("turtle", "Turtle", "🐢", "rare", 130, 9, 18, 34, ("overworld",),
                   (("Scute", 30, 1, 1),)),
    "spider": _mob("spider", "Spider", "🕷️", "uncommon", 80, 15, 5, 20, ("overworld",),
                   (("String", 60, 1, 3), ("Spider Eye", 22, 1, 1))),
    "zombie": _mob("zombie", "Zombie", "🧟", "uncommon", 95, 15, 6, 24, ("overworld",),
                   (("Rotten Flesh", 70, 1, 3), ("Iron Ingot", 12, 1, 1))),
    "skeleton": _mob("skeleton", "Skeleton", "🏹", "uncommon", 80, 18, 4, 24, ("overworld",),
                     (("Bone", 70, 1, 3), ("Arrow", 55, 1, 5))),
    "creeper": _mob("creeper", "Creeper", "💥", "rare", 70, 26, 3, 38, ("overworld",),
                    (("Gunpowder", 70, 1, 3),)),
    "enderman": _mob("enderman", "Enderman", "👁️", "epic", 110, 30, 8, 55, ("overworld", "end"),
                     (("Ender Pearl", 45, 1, 2),)),
    # Nether
    "blaze": _mob("blaze", "Blaze", "🔥", "epic", 100, 32, 6, 62, ("nether",),
                  (("Blaze Rod", 40, 1, 2),)),
    "magma_cube": _mob("magma_cube", "Magma Cube", "🧱", "rare", 110, 20, 12, 34, ("nether",),
                       (("Magma Cream", 35, 1, 2),)),
    "wither_skeleton": _mob("wither_skeleton", "Wither Skeleton", "💀", "legendary", 150, 38, 14, 95, ("nether",),
                            (("Wither Skeleton Skull", 8, 1, 1), ("Coal", 50, 1, 3))),
    "ghast": _mob("ghast", "Ghast", "👻", "epic", 90, 34, 5, 70, ("nether",),
                  (("Ghast Tear", 25, 1, 1), ("Gunpowder", 50, 1, 2))),
    "hoglin": _mob("hoglin", "Hoglin", "🐗", "rare", 125, 24, 9, 45, ("nether",),
                   (("Raw Porkchop", 60, 2, 4),)),
    # End
    "endermite": _mob("endermite", "Endermite", "🐛", "uncommon", 45, 14, 3, 22, ("end",)),
    "shulker": _mob("shulker", "Shulker", "🟪", "epic", 120, 22, 20, 66, ("end",),
                    (("Shulker Shell", 30, 1, 1),)),
    "phantom": _mob("phantom", "Phantom", "🦇", "rare", 85, 24, 4, 44, ("end", "overworld"),
                    (("Phantom Membrane", 35, 1, 1),)),
    "ender_dragon": _mob("ender_dragon", "Ender Dragon", "🐉", "mythic", 420, 55, 22, 500, ("end",),
                         (("Dragon Egg", 2, 1, 1), ("Dragon's Breath", 20, 1, 1)),
                         catchable=False),
}


def biome_mobs(biome: str) -> list[Mob]:
    """Return every mob that can spawn in ``biome`` (unknown biomes are empty)."""

    return [mob for mob in MOBS.values() if biome in mob.biomes]


def mob_by_name(name: str) -> Mob | None:
    needle = (name or "").strip().lower()
    if needle in MOBS:
        return MOBS[needle]
    for mob in MOBS.values():
        if mob.name.lower() == needle or mob.emoji == name:
            return mob
    return None


# ---------------------------------------------------------------------------
# Items, gear and consumables
# ---------------------------------------------------------------------------

# Emoji shown next to an item name in embeds.
ITEM_EMOJI: dict[str, str] = {
    "Raw Porkchop": "🥩", "Raw Beef": "🥩", "Mutton": "🍖", "Raw Chicken": "🍗",
    "Leather": "🟫", "Wool": "🧶", "Feather": "🪶", "Rabbit Hide": "🟫",
    "Rabbit's Foot": "🐾", "Bone": "🦴", "Wolf Fang": "🦷", "Sweet Berries": "🍓",
    "Bamboo": "🎋", "Fish": "🐟", "Snowball": "❄️", "Honeycomb": "🍯",
    "Honey Bottle": "🍯", "Ink Sac": "🖤", "Scute": "🛡️", "String": "🧵",
    "Spider Eye": "👁️", "Rotten Flesh": "🧟", "Iron Ingot": "🔩", "Arrow": "🏹",
    "Gunpowder": "💥", "Ender Pearl": "🟣", "Blaze Rod": "🔥", "Magma Cream": "🫧",
    "Wither Skeleton Skull": "💀", "Ghast Tear": "💧", "Shulker Shell": "🟪",
    "Phantom Membrane": "🦇", "Dragon Egg": "🥚", "Dragon's Breath": "🐉",
    "Cobblestone": "🪨", "Coal": "⚫", "Iron Ore": "🪨", "Gold Ore": "🪨",
    "Diamond": "💎", "Emerald": "🟢", "Ancient Debris": "🟤", "Gold Ingot": "🟡",
    "Netherite Scrap": "⬛", "Elytra Fragment": "🪽", "Beacon": "🔆",
    "Enchanted Book": "📘", "Golden Apple": "🍎", "Enchanted Golden Apple": "🍏",
    "Cooked Beef": "🍖", "Oak Planks": "🪵", "Stone Bricks": "🧱",
    "Wooden Crate": "📦", "Iron Crate": "📦", "Diamond Crate": "📦",
    "Wooden Pickaxe": "⛏️", "Stone Pickaxe": "⛏️", "Iron Pickaxe": "⛏️",
    "Diamond Pickaxe": "⛏️", "Netherite Pickaxe": "⛏️",
    "Wooden Sword": "🗡️", "Stone Sword": "🗡️", "Iron Sword": "🗡️",
    "Diamond Sword": "🗡️", "Netherite Sword": "🗡️",
    "Leather Armor": "🥋", "Iron Armor": "🛡️", "Diamond Armor": "🛡️",
    "Netherite Armor": "🛡️", "Luck Charm": "🍀", "Emerald Charm": "🟢",
}

DEFAULT_ITEM_EMOJI = "📦"


@dataclass(frozen=True)
class Gear:
    name: str
    slot: str
    rarity: str
    price: int
    attack: int = 0
    defense: int = 0
    mining: int = 0
    luck: int = 0
    durability: int = 0


def _gear(name, slot, rarity, price, *, attack=0, defense=0, mining=0, luck=0, durability=0):
    return Gear(name, slot, rarity, price, attack, defense, mining, luck, durability)


GEAR: dict[str, Gear] = {
    "Wooden Pickaxe": _gear("Wooden Pickaxe", "pickaxe", "common", 250, mining=2, durability=60),
    "Stone Pickaxe": _gear("Stone Pickaxe", "pickaxe", "common", 600, mining=4, durability=130),
    "Iron Pickaxe": _gear("Iron Pickaxe", "pickaxe", "uncommon", 1_500, mining=7, durability=250),
    "Diamond Pickaxe": _gear("Diamond Pickaxe", "pickaxe", "rare", 5_000, mining=11, durability=780),
    "Netherite Pickaxe": _gear("Netherite Pickaxe", "pickaxe", "legendary", 20_000, mining=16, durability=1_500),
    "Wooden Sword": _gear("Wooden Sword", "sword", "common", 200, attack=3, durability=60),
    "Stone Sword": _gear("Stone Sword", "sword", "common", 500, attack=6, durability=130),
    "Iron Sword": _gear("Iron Sword", "sword", "uncommon", 1_400, attack=10, durability=250),
    "Diamond Sword": _gear("Diamond Sword", "sword", "rare", 4_500, attack=16, durability=780),
    "Netherite Sword": _gear("Netherite Sword", "sword", "legendary", 18_000, attack=24, durability=1_500),
    "Leather Armor": _gear("Leather Armor", "armor", "common", 400, defense=3, durability=80),
    "Iron Armor": _gear("Iron Armor", "armor", "uncommon", 1_800, defense=7, durability=240),
    "Diamond Armor": _gear("Diamond Armor", "armor", "rare", 6_000, defense=13, durability=720),
    "Netherite Armor": _gear("Netherite Armor", "armor", "legendary", 22_000, defense=20, durability=1_400),
    "Luck Charm": _gear("Luck Charm", "charm", "rare", 3_000, luck=3),
    "Emerald Charm": _gear("Emerald Charm", "charm", "epic", 8_000, luck=6),
}

SLOTS = ("pickaxe", "sword", "armor", "charm")


@dataclass(frozen=True)
class Consumable:
    name: str
    price: int
    rarity: str
    xp: int = 0
    coins: int = 0
    strength: int = 0
    defense: int = 0
    luck: int = 0
    description: str = ""


CONSUMABLES: dict[str, Consumable] = {
    "Cooked Beef": Consumable("Cooked Beef", 60, "common", xp=15, description="A hearty meal that grants a little XP."),
    "Golden Apple": Consumable("Golden Apple", 600, "uncommon", xp=120, strength=1, description="Restores vigour and permanently raises strength by 1."),
    "Enchanted Golden Apple": Consumable("Enchanted Golden Apple", 4_500, "legendary", xp=600, strength=2, defense=2, luck=1, description="A rare feast that raises three stats."),
    "Enchanted Book": Consumable("Enchanted Book", 2_500, "rare", xp=450, description="Studying it grants a burst of XP."),
    "Honey Bottle": Consumable("Honey Bottle", 120, "common", xp=40, description="Sweet and soothing; grants XP."),
}

# Materials that can be sold even though they are not in the shop.
BASE_SELL: dict[str, int] = {
    "Cobblestone": 3, "Coal": 8, "Iron Ore": 12, "Gold Ore": 20, "Diamond": 450,
    "Emerald": 600, "Ancient Debris": 1_200, "Iron Ingot": 40, "Gold Ingot": 90,
    "Netherite Scrap": 900, "Elytra Fragment": 2_500, "Beacon": 5_000,
    "Enchanted Book": 1_200, "Golden Apple": 300, "Enchanted Golden Apple": 2_200,
    "Cooked Beef": 25, "Oak Planks": 6, "Stone Bricks": 10,
}

# ---------------------------------------------------------------------------
# Crates
# ---------------------------------------------------------------------------

CRATES: dict[str, dict[str, object]] = {
    "Wooden Crate": {
        "price": 750,
        "emoji": "📦",
        "description": "Cheap village stock: stone, coal and the odd ingot.",
        "loot": (
            ("Cobblestone", 400, 8, 20),
            ("Coal", 250, 3, 8),
            ("Oak Planks", 180, 4, 10),
            ("Iron Ingot", 90, 1, 3),
            ("Golden Apple", 18, 1, 1),
        ),
    },
    "Iron Crate": {
        "price": 3_000,
        "emoji": "🎁",
        "description": "A sturdy chest with ingots, gear and a shot at a diamond.",
        "loot": (
            ("Iron Ingot", 300, 4, 10),
            ("Gold Ingot", 200, 2, 6),
            ("Diamond", 70, 1, 2),
            ("Iron Sword", 35, 1, 1),
            ("Enchanted Book", 15, 1, 1),
        ),
    },
    "Diamond Crate": {
        "price": 12_000,
        "emoji": "💠",
        "description": "Deepslate treasure: diamonds, netherite and rare gear.",
        "loot": (
            ("Diamond", 260, 3, 8),
            ("Netherite Scrap", 120, 1, 3),
            ("Diamond Sword", 45, 1, 1),
            ("Elytra Fragment", 18, 1, 1),
            ("Beacon", 4, 1, 1),
        ),
    },
}


def crate_loot(name: str) -> tuple[tuple[str, int, int, int], ...]:
    crate = CRATES.get(_canonical(name))
    return tuple(crate["loot"]) if crate else ()


# ---------------------------------------------------------------------------
# Shop
# ---------------------------------------------------------------------------

# kind is stored on RPGItem: "crate", "gear", "shop" or "charm".
SHOP: dict[str, dict[str, object]] = {}


def _register_shop() -> None:
    for name, crate in CRATES.items():
        SHOP[name] = {
            "kind": "crate",
            "price": int(crate["price"]),
            "rarity": "rare" if "Diamond" in name else ("uncommon" if "Iron" in name else "common"),
        }
    for name, gear in GEAR.items():
        SHOP[name] = {
            "kind": "charm" if gear.slot == "charm" else "gear",
            "price": gear.price,
            "rarity": gear.rarity,
            "slot": gear.slot,
        }
    for name, item in CONSUMABLES.items():
        SHOP[name] = {
            "kind": "shop",
            "price": item.price,
            "rarity": item.rarity,
        }


_register_shop()


# ---------------------------------------------------------------------------
# Quests
# ---------------------------------------------------------------------------

QUESTS: tuple[dict[str, object], ...] = (
    {
        "code": "first_steps",
        "name": "A Miner's Start",
        "description": "Mine 10 times to learn the pickaxe.",
        "type": "main",
        "objective_type": "mine",
        "objective_target": None,
        "objective_count": 10,
        "reward_xp": 150,
        "reward_coins": 500,
        "reward_items": {"Coal": 3},
    },
    {
        "code": "hunt_small_game",
        "name": "Small Game Hunter",
        "description": "Hunt 10 times in any biome.",
        "type": "daily",
        "objective_type": "hunt",
        "objective_target": None,
        "objective_count": 10,
        "reward_xp": 200,
        "reward_coins": 750,
        "reward_items": {"Raw Beef": 4},
    },
    {
        "code": "zombie_problem",
        "name": "The Zombie Problem",
        "description": "Defeat 5 zombies in battle.",
        "type": "daily",
        "objective_type": "defeat",
        "objective_target": "Zombie",
        "objective_count": 5,
        "reward_xp": 250,
        "reward_coins": 900,
        "reward_items": {"Iron Ingot": 2},
    },
    {
        "code": "crate_opener",
        "name": "Crate Expectations",
        "description": "Open 5 crates.",
        "type": "weekly",
        "objective_type": "crate",
        "objective_target": None,
        "objective_count": 5,
        "reward_xp": 300,
        "reward_coins": 1_200,
        "reward_items": {"Iron Crate": 1},
    },
    {
        "code": "emerald_hoarder",
        "name": "Emerald Hoarder",
        "description": "Hold 25,000 emeralds in wallet and bank together.",
        "type": "main",
        "objective_type": "coins",
        "objective_target": None,
        "objective_count": 25_000,
        "reward_xp": 500,
        "reward_coins": 2_000,
        "reward_items": {"Emerald": 2},
    },
    {
        "code": "dragon_slayer",
        "name": "Dragon Slayer",
        "description": "Defeat the Ender Dragon once.",
        "type": "main",
        "objective_type": "defeat",
        "objective_target": "Ender Dragon",
        "objective_count": 1,
        "reward_xp": 2_000,
        "reward_coins": 10_000,
        "reward_items": {"Diamond": 5},
    },
)


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------

ACHIEVEMENTS: tuple[dict[str, object], ...] = (
    {
        "code": "first_mine",
        "name": "First Swing",
        "description": "Mine for the first time.",
        "category": "mining",
        "requirement_type": "mines",
        "requirement_count": 1,
        "reward_xp": 50,
        "reward_coins": 150,
        "icon_emoji": "⛏️",
    },
    {
        "code": "miner_100",
        "name": "Deep Dweller",
        "description": "Mine 100 times.",
        "category": "mining",
        "requirement_type": "mines",
        "requirement_count": 100,
        "reward_xp": 500,
        "reward_coins": 2_000,
        "icon_emoji": "🪨",
    },
    {
        "code": "first_hunt",
        "name": "Into the Wild",
        "description": "Complete your first hunt.",
        "category": "hunting",
        "requirement_type": "hunts",
        "requirement_count": 1,
        "reward_xp": 50,
        "reward_coins": 150,
        "icon_emoji": "🏹",
    },
    {
        "code": "hunter_100",
        "name": "Apex Predator",
        "description": "Complete 100 hunts.",
        "category": "hunting",
        "requirement_type": "hunts",
        "requirement_count": 100,
        "reward_xp": 600,
        "reward_coins": 2_500,
        "icon_emoji": "🐺",
    },
    {
        "code": "first_pet",
        "name": "Tamed",
        "description": "Catch your first pet.",
        "category": "collection",
        "requirement_type": "pets_caught",
        "requirement_count": 1,
        "reward_xp": 75,
        "reward_coins": 200,
        "icon_emoji": "🐾",
    },
    {
        "code": "zookeeper",
        "name": "Zookeeper",
        "description": "Collect 25 different pets.",
        "category": "collection",
        "requirement_type": "pets_caught",
        "requirement_count": 25,
        "reward_xp": 800,
        "reward_coins": 4_000,
        "icon_emoji": "🦁",
    },
    {
        "code": "first_win",
        "name": "Blooded",
        "description": "Win your first battle.",
        "category": "battle",
        "requirement_type": "battle_wins",
        "requirement_count": 1,
        "reward_xp": 100,
        "reward_coins": 300,
        "icon_emoji": "⚔️",
    },
    {
        "code": "champion",
        "name": "Champion of the Realm",
        "description": "Win 50 battles.",
        "category": "battle",
        "requirement_type": "battle_wins",
        "requirement_count": 50,
        "reward_xp": 1_000,
        "reward_coins": 5_000,
        "icon_emoji": "🏆",
    },
    {
        "code": "rich",
        "name": "Emerald Baron",
        "description": "Hold 100,000 emeralds.",
        "category": "economy",
        "requirement_type": "total_coins",
        "requirement_count": 100_000,
        "reward_xp": 1_000,
        "reward_coins": 5_000,
        "icon_emoji": "🟢",
    },
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _canonical(name: str) -> str:
    """Case-insensitive lookup that also accepts snake_case crate keys."""

    raw = (name or "").strip()
    if raw in SHOP or raw in CRATES or raw in GEAR or raw in CONSUMABLES:
        return raw
    needle = raw.lower().replace("_", " ")
    for table in (SHOP, CRATES, GEAR, CONSUMABLES):
        for key in table:
            if key.lower() == needle:
                return key
    return raw


def canonical_name(name: str) -> str:
    return _canonical(name)


def item_emoji(name: str) -> str:
    if name in ITEM_EMOJI:
        return ITEM_EMOJI[name]
    mob = mob_by_name(name)
    if mob:
        return mob.emoji
    return DEFAULT_ITEM_EMOJI


def item_rarity(name: str) -> str:
    key = _canonical(name)
    if key in GEAR:
        return GEAR[key].rarity
    if key in CONSUMABLES:
        return CONSUMABLES[key].rarity
    if key in SHOP:
        return str(SHOP[key].get("rarity", "common"))
    mob = mob_by_name(name)
    if mob:
        return mob.rarity
    return "common"


def item_sell_value(name: str) -> int:
    key = _canonical(name)
    if key in SHOP:
        return max(1, int(SHOP[key]["price"]) // 2)
    if key in BASE_SELL:
        return BASE_SELL[key]
    if key in GEAR:
        return max(1, GEAR[key].price // 2)
    return 5


def shop_entry(name: str) -> dict[str, object] | None:
    key = _canonical(name)
    entry = SHOP.get(key)
    return dict(entry) if entry else None


def rarity_emoji(rarity: str) -> str:
    return str(RARITIES.get(rarity, RARITIES["common"])["emoji"])


def rarity_colour(rarity: str) -> int:
    return int(RARITIES.get(rarity, RARITIES["common"])["colour"])


def weighted_choice(rng, entries: Sequence[tuple[T, int]]) -> T:
    """Pick one entry from ``(value, weight)`` pairs using ``rng``."""

    if not entries:
        raise ValueError("weighted_choice needs at least one entry")
    total = sum(max(0, weight) for _, weight in entries)
    if total <= 0:
        return entries[0][0]
    roll = rng.uniform(0, total)
    cursor = 0.0
    for value, weight in entries:
        cursor += max(0, weight)
        if roll <= cursor:
            return value
    return entries[-1][0]


def level_for_xp(xp: int) -> int:
    """Square-root style curve: level 1 at 0 XP, level 2 at 100, 3 at 400 ..."""

    if xp <= 0:
        return 1
    level = 1
    while xp >= 100 * level * level:
        level += 1
    return level


def xp_for_level(level: int) -> int:
    return 100 * max(0, level - 1) ** 2
