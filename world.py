from models import Enemy, Room, Player, Item
from dice import roll


# Zone layout: how many normal rooms precede the boss room in each zone.
# Zone 3 is special — it has no normal rooms, only the final boss.
ZONE_NORMAL_ROOMS = {1: 3, 2: 3, 3: 0}


def _effective_level(player_level: int, zone: int) -> int:
    """
    Enemies in later zones scale up independently of player level,
    so zone 2 is always harder than zone 1 even without levelling.
    """
    return player_level + (zone - 1)


# ------------------------------------------------------------------
# Loot
# ------------------------------------------------------------------

def _make_health_potion(tier: int) -> Item:
    """tier 1 = small (10 HP), tier 2 = greater (20 HP)."""
    if tier == 1:
        return Item("Health Potion",         "Restores 10 HP", "consumable", "hp", 10, uses=1)
    return     Item("Greater Health Potion", "Restores 20 HP", "consumable", "hp", 20, uses=1)

def _make_shield() -> Item:
    return Item("Sturdy Shield", "+2 AC",       "armor",  "ac",           2)

def _make_blade() -> Item:
    return Item("Sharp Blade",   "+1 to attack", "weapon", "attack_bonus", 1)


def build_loot_table(effective_level: int, is_boss: bool) -> list:
    """
    Returns a list of (Item, drop_chance_percent) tuples.
    Drop chance is rolled per item independently after combat.
    Bosses always drop at least one item (100% slot).
    """
    if is_boss:
        table = [(_make_health_potion(2), 100)]       # guaranteed greater potion
        table.append((_make_blade(),              50)) # 50% sharp blade
    elif effective_level >= 2:
        table = [
            (_make_health_potion(1), 35),
            (_make_health_potion(2), 25),
            (_make_shield(),         15),
        ]
    else:
        table = [
            (_make_health_potion(1), 40),
            (_make_shield(),         10),
        ]
    return table


# ------------------------------------------------------------------
# Enemy stat blocks
# ------------------------------------------------------------------

def build_enemy_stat_block(name: str, short_name: str, effective_level: int, is_boss: bool = False) -> Enemy:
    """
    Create a fully scaled Enemy from a name and effective level.
    All numbers are decided here by Python — the LLM only provides the name.
    """
    if is_boss:
        max_hp       = 20 + (effective_level * 10)
        ac           = 12 + effective_level
        attack_bonus = effective_level + 2
        damage_dice  = "1d10"
        damage_bonus = effective_level
        xp_reward    = effective_level * 300
    else:
        max_hp       = 8 + (effective_level * 6) + roll(2, 4)
        ac           = 10 + effective_level
        attack_bonus = effective_level
        damage_dice  = "1d6"
        damage_bonus = max(0, effective_level - 1)
        xp_reward    = effective_level * 100

    return Enemy(
        name=name,
        short_name=short_name,
        description="",
        level=effective_level,
        max_hp=max_hp,
        current_hp=max_hp,
        ac=ac,
        attack_bonus=attack_bonus,
        damage_dice=damage_dice,
        damage_bonus=damage_bonus,
        xp_reward=xp_reward,
        loot_table=build_loot_table(effective_level, is_boss),
        is_boss=is_boss,
    )


def generate_zone(zone: int, player: Player, setting: str, creation_handler) -> list[Room]:
    """
    Build all rooms for a zone. Each room's enemy is:
      - named by the LLM via creation_handler.generate_enemy()
      - stat-scaled by build_enemy_stat_block()
    Room descriptions are left empty here; the narrator fills them lazily
    when the player enters each room (Phase 3).
    """
    rooms = []
    room_id_base = (zone - 1) * 4      # rooms 0-3, 4-7, 8-11 for zones 1-3
    eff_level = _effective_level(player.level, zone)

    # Normal rooms
    normal_count = ZONE_NORMAL_ROOMS[zone]
    for i in range(normal_count):
        enemy_name       = creation_handler.generate_enemy(setting)
        enemy_short_name = creation_handler.generate_enemy_short_name(enemy_name)
        enemy = build_enemy_stat_block(enemy_name, enemy_short_name, eff_level, is_boss=False)
        rooms.append(Room(room_id=room_id_base + i, zone=zone, enemy=enemy))

    # Boss / mini-boss room (every zone has one)
    boss_name       = creation_handler.generate_enemy(setting)
    boss_short_name = creation_handler.generate_enemy_short_name(boss_name)
    is_final = (zone == 3)
    boss = build_enemy_stat_block(boss_name, boss_short_name, eff_level, is_boss=True)
    boss.is_boss = True     # already set, but explicit for clarity on final boss
    rooms.append(Room(room_id=room_id_base + normal_count, zone=zone, enemy=boss))

    return rooms
