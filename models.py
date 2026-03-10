from dataclasses import dataclass, field
from typing import Optional


# XP required to reach each level (index = level).
# Tuned so a full run of 9 rooms (zone 1: 3+boss, zone 2: 3+boss, zone 3: boss)
# brings the player to roughly level 5-6 by the final boss.
XP_THRESHOLDS = [0, 0, 200, 500, 900, 1400, 2000, 2700, 3500]


@dataclass
class Item:
    name: str
    description: str
    item_type: str          # "weapon" | "armor" | "consumable"
    effect_stat: str        # "ac" | "hp" | "damage_bonus" | "attack_bonus"
    effect_value: int
    uses: Optional[int] = None  # None = permanent equipment, int = consumable charges


@dataclass
class Player:
    name: str
    class_name: str         # "Warrior" | "Rogue" | "Mage"
    level: int = 1
    xp: int = 0

    # core stats
    STR: int = 10
    DEX: int = 10
    CON: int = 10
    INT: int = 10
    WIS: int = 10
    CHA: int = 10

    # derived — set by character_creation() after stats are rolled
    max_hp: int = 10
    current_hp: int = 10
    ac: int = 10
    attack_bonus: int = 0
    damage_dice: str = "1d6"
    damage_bonus: int = 0

    inventory: list = field(default_factory=list)       # list[Item]
    spell_slots: dict = field(default_factory=dict)     # {slot_level: remaining_count}

    @property
    def xp_to_next_level(self) -> int:
        if self.level >= len(XP_THRESHOLDS) - 1:
            return 0  # max level reached
        return XP_THRESHOLDS[self.level + 1] - self.xp

    @property
    def is_alive(self) -> bool:
        return self.current_hp > 0

    @property
    def hp_display(self) -> str:
        return f"{self.current_hp}/{self.max_hp}"

    @property
    def STR_mod(self) -> int:
        return (self.STR - 10) // 2

    @property
    def DEX_mod(self) -> int:
        return (self.DEX - 10) // 2

    @property
    def CON_mod(self) -> int:
        return (self.CON - 10) // 2

    @property
    def INT_mod(self) -> int:
        return (self.INT - 10) // 2

    @property
    def WIS_mod(self) -> int:
        return (self.WIS - 10) // 2

    @property
    def CHA_mod(self) -> int:
        return (self.CHA - 10) // 2


@dataclass
class Enemy:
    name: str          # long descriptive name — used for image generation and narration
    short_name: str    # short display name — used in UI buttons and stat panels
    description: str
    level: int
    max_hp: int
    current_hp: int
    ac: int
    attack_bonus: int
    damage_dice: str
    damage_bonus: int
    xp_reward: int
    loot_table: list = field(default_factory=list)  # list of (Item, drop_chance_percent) tuples
    is_boss: bool = False

    @property
    def is_alive(self) -> bool:
        return self.current_hp > 0

    @property
    def hp_display(self) -> str:
        return f"{self.current_hp}/{self.max_hp}"


@dataclass
class Room:
    room_id: int
    zone: int
    description: str = ""
    enemy: Optional[Enemy] = None
    loot: list = field(default_factory=list)    # list[Item]
    visited: bool = False
