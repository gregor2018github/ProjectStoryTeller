from models import Enemy, Room, Player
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


def build_enemy_stat_block(name: str, effective_level: int, is_boss: bool = False) -> Enemy:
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
        description="",         # filled in by narrator in Phase 3
        level=effective_level,
        max_hp=max_hp,
        current_hp=max_hp,
        ac=ac,
        attack_bonus=attack_bonus,
        damage_dice=damage_dice,
        damage_bonus=damage_bonus,
        xp_reward=xp_reward,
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
        enemy_name = creation_handler.generate_enemy(setting)
        enemy = build_enemy_stat_block(enemy_name, eff_level, is_boss=False)
        rooms.append(Room(room_id=room_id_base + i, zone=zone, enemy=enemy))

    # Boss / mini-boss room (every zone has one)
    boss_name = creation_handler.generate_enemy(setting)
    is_final = (zone == 3)
    boss = build_enemy_stat_block(boss_name, eff_level, is_boss=True)
    boss.is_boss = True     # already set, but explicit for clarity on final boss
    rooms.append(Room(room_id=room_id_base + normal_count, zone=zone, enemy=boss))

    return rooms
