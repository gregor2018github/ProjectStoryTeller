from models import Player
from dice import roll, roll_stat, stat_modifier


CLASS_CONFIGS = {
    "Warrior": {
        "hit_die":      10,
        "primary_stat": "STR",
        "damage_dice":  "1d10",
        "description":  "High HP and powerful melee strikes. Uses STR for attack and damage.",
        "spell_slots":  {},
    },
    "Rogue": {
        "hit_die":      8,
        "primary_stat": "DEX",
        "damage_dice":  "1d8",
        "description":  "Fast and precise. Uses DEX for attack, damage, and AC. Deals bonus damage on the first strike of combat.",
        "spell_slots":  {},
    },
    "Mage": {
        "hit_die":      6,
        "primary_stat": "INT",
        "damage_dice":  "1d6",
        "description":  "Fragile but deadly. Spells bypass enemy AC entirely. Starts with 3 spell slots.",
        "spell_slots":  {1: 3},
    },
}


def _pick_class() -> str:
    classes = list(CLASS_CONFIGS.keys())
    print("\nChoose your class:")
    for i, cls in enumerate(classes):
        print(f"  [{i}] {cls} — {CLASS_CONFIGS[cls]['description']}")
    while True:
        try:
            choice = int(input("> "))
            if 0 <= choice < len(classes):
                return classes[choice]
        except ValueError:
            pass
        print("Please enter a valid number.")


def _roll_and_display_stats() -> dict:
    stat_names = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
    print("\nRolling stats (4d6, drop lowest)...")
    stats = {s: roll_stat() for s in stat_names}
    for name, val in stats.items():
        mod = stat_modifier(val)
        sign = "+" if mod >= 0 else ""
        print(f"  {name}: {val:2d}  ({sign}{mod})")
    return stats


def character_creation() -> Player:
    print("\n=== Character Creation ===")

    name = input("\nEnter your character's name: ").strip() or "Adventurer"
    class_name = _pick_class()
    cfg = CLASS_CONFIGS[class_name]
    stats = _roll_and_display_stats()

    # HP at level 1: take the full hit die value (DnD 5e rule — no randomness at start).
    # Minimum is half the hit die so a terrible CON roll can't make you unplayable.
    con_mod = stat_modifier(stats["CON"])
    max_hp = max(cfg["hit_die"] // 2, cfg["hit_die"] + con_mod)

    # AC: 10 + DEX modifier (unarmored)
    ac = 10 + stat_modifier(stats["DEX"])

    # Attack and damage bonus from primary stat
    primary_mod = stat_modifier(stats[cfg["primary_stat"]])

    player = Player(
        name=name,
        class_name=class_name,
        STR=stats["STR"], DEX=stats["DEX"], CON=stats["CON"],
        INT=stats["INT"], WIS=stats["WIS"], CHA=stats["CHA"],
        max_hp=max_hp,
        current_hp=max_hp,
        ac=ac,
        attack_bonus=primary_mod,
        damage_dice=cfg["damage_dice"],
        damage_bonus=primary_mod,
        spell_slots=dict(cfg["spell_slots"]),   # copy so CLASS_CONFIGS is not mutated
    )

    atk_sign = "+" if player.attack_bonus >= 0 else ""
    dmg_sign = "+" if player.damage_bonus >= 0 else ""
    print(f"\n{name} the {class_name} is ready for adventure!")
    print(f"  HP: {player.hp_display}  |  AC: {ac}"
          f"  |  Attack: {atk_sign}{player.attack_bonus}"
          f"  |  Damage: {cfg['damage_dice']}{dmg_sign}{player.damage_bonus}")
    return player
