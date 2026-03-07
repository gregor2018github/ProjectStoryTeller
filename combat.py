from models import Player, Enemy, XP_THRESHOLDS
from dice import roll_d20, roll, parse_damage_dice, parse_damage_dice_doubled, is_critical_hit, is_fumble
from character import CLASS_CONFIGS
import random


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------

def _resolve_attack(
    attacker_name: str, attack_bonus: int, damage_dice: str, damage_bonus: int,
    defender_name: str, defender_ac: int, defender,
    extra_damage_dice: str = None
) -> dict:
    """
    Roll one attack, mutate defender.current_hp, return a result dict for narration.
    extra_damage_dice: optional bonus dice string (e.g. Rogue first-strike "1d6").
    """
    roll_result  = roll_d20()
    crit         = is_critical_hit(roll_result)
    fumble_flag  = is_fumble(roll_result)
    total_roll   = roll_result + attack_bonus
    hit          = not fumble_flag and (crit or total_roll >= defender_ac)

    damage = 0
    if hit:
        if crit:
            damage = parse_damage_dice_doubled(damage_dice) + damage_bonus
            if extra_damage_dice:
                damage += parse_damage_dice_doubled(extra_damage_dice)
        else:
            damage = parse_damage_dice(damage_dice) + damage_bonus
            if extra_damage_dice:
                damage += parse_damage_dice(extra_damage_dice)
        damage = max(0, damage)
        defender.current_hp = max(0, defender.current_hp - damage)

    return {
        "attacker_name":    attacker_name,
        "defender_name":    defender_name,
        "roll":             roll_result,
        "attack_bonus":     attack_bonus,
        "total_roll":       total_roll,
        "defender_ac":      defender_ac,
        "is_hit":           hit,
        "is_crit":          crit,
        "is_fumble":        fumble_flag,
        "damage":           damage,
        "defender_hp_after": defender.current_hp,
        "defender_max_hp":   defender.max_hp,
    }


def _roll_initiative(player: Player, enemy: Enemy) -> tuple[str, str]:
    """Return ('player', 'enemy') or ('enemy', 'player'). Ties go to player."""
    p_init = roll_d20() + player.DEX_mod
    e_init = roll_d20() + max(0, enemy.level - 1)   # enemy uses level as DEX proxy
    return ("player", "enemy") if p_init >= e_init else ("enemy", "player")


def _attempt_flee(player: Player) -> bool:
    """d20 + DEX_mod vs DC 12."""
    return (roll_d20() + player.DEX_mod) >= 12


def _check_level_up(player: Player) -> bool:
    if player.level >= len(XP_THRESHOLDS) - 1:
        return False
    return player.xp >= XP_THRESHOLDS[player.level + 1]


def _apply_permanent_item(player: Player, item) -> None:
    """Immediately apply a permanent equipment item to the player's stats."""
    if item.effect_stat == "ac":
        player.ac += item.effect_value
    elif item.effect_stat == "attack_bonus":
        player.attack_bonus += item.effect_value
    elif item.effect_stat == "damage_bonus":
        player.damage_bonus += item.effect_value


def _roll_loot(player: Player, enemy: Enemy) -> None:
    """Roll each entry in the enemy's loot table and apply drops."""
    dropped = []
    for item, chance in enemy.loot_table:
        if random.randint(1, 100) <= chance:
            dropped.append(item)
            if item.uses is not None:               # consumable → goes to inventory
                player.inventory.append(item)
            else:                                   # permanent → applied immediately
                _apply_permanent_item(player, item)

    if dropped:
        for item in dropped:
            if item.uses is not None:
                print(f"  Loot: {item.name} added to inventory  ({item.description})")
            else:
                print(f"  Loot: {item.name} equipped!  ({item.description})")
    else:
        print("  No loot dropped.")


def _apply_level_up(player: Player) -> int:
    """Apply level-up bonuses. Returns the old level."""
    old_level = player.level
    cfg = CLASS_CONFIGS[player.class_name]
    player.level += 1
    hp_gain = max(1, roll(1, cfg["hit_die"]) + player.CON_mod)
    player.max_hp    += hp_gain
    player.current_hp = player.max_hp       # full heal on level-up
    player.attack_bonus += 1
    if player.level % 2 == 0:              # damage bonus every even level
        player.damage_bonus += 1
    if player.class_name == "Mage":
        slot_level = max(1, player.level // 2)
        player.spell_slots[slot_level] = player.spell_slots.get(slot_level, 0) + 1
    return old_level


def _print_status(player: Player, enemy: Enemy):
    p  = f"{player.name}: HP {player.hp_display}"
    e  = f"{enemy.name}: HP {enemy.hp_display}"
    print(f"\n  {p}  |  {e}")


def _get_player_action(player: Player) -> str:
    """Show context-sensitive action menu and return chosen action string."""
    print("\nWhat do you do?")
    options: dict[str, str] = {}
    key = 1

    options[str(key)] = "attack"
    print(f"  [{key}] Attack")
    key += 1

    if player.class_name == "Mage":
        slots_left = sum(player.spell_slots.values())
        if slots_left > 0:
            options[str(key)] = "spell"
            print(f"  [{key}] Cast spell  ({slots_left} slot(s) remaining)")
            key += 1

    consumables = [it for it in player.inventory if it.uses is not None]
    if consumables:
        options[str(key)] = "item"
        print(f"  [{key}] Use {consumables[0].name}")
        key += 1

    options[str(key)] = "flee"
    print(f"  [{key}] Flee")

    while True:
        choice = input("> ").strip()
        if choice in options:
            return options[choice]
        print("Invalid choice.")


# ------------------------------------------------------------------
# Public interface
# ------------------------------------------------------------------

def combat_loop(player: Player, enemy: Enemy, narrator) -> str:
    """
    Run a full combat encounter.
    Returns: 'victory' | 'fled' | 'dead'
    """
    narrator.narrate_combat_start(enemy, player)

    first, second = _roll_initiative(player, enemy)
    who_first = "You" if first == "player" else enemy.name
    print(f"  Initiative: {who_first} go{'es' if first == 'enemy' else ''} first!")

    first_round = True

    while player.is_alive and enemy.is_alive:
        _print_status(player, enemy)

        for turn in (first, second):
            if not player.is_alive or not enemy.is_alive:
                break

            if turn == "player":
                action = _get_player_action(player)

                if action == "attack":
                    # Rogue first-strike: +1d6 on the very first attack when going first
                    extra = (
                        "1d6"
                        if player.class_name == "Rogue" and first_round and first == "player"
                        else None
                    )
                    result = _resolve_attack(
                        player.name, player.attack_bonus, player.damage_dice, player.damage_bonus,
                        enemy.name, enemy.ac, enemy,
                        extra_damage_dice=extra,
                    )
                    narrator.narrate_attack(result)

                elif action == "spell":
                    # Use the highest available slot; auto-hit; damage = dice + INT_mod*2
                    available = {k: v for k, v in player.spell_slots.items() if v > 0}
                    slot = max(available)
                    player.spell_slots[slot] -= 1
                    spell_dmg = max(1, parse_damage_dice(player.damage_dice) + player.INT_mod * 2)
                    enemy.current_hp = max(0, enemy.current_hp - spell_dmg)
                    narrator.narrate_spell(player, enemy, spell_dmg)

                elif action == "item":
                    consumables = [(i, it) for i, it in enumerate(player.inventory) if it.uses is not None]
                    idx, item = consumables[0]
                    if item.effect_stat == "hp":
                        heal = item.effect_value
                        player.current_hp = min(player.max_hp, player.current_hp + heal)
                        print(f"  Used {item.name}: restored {heal} HP  →  {player.hp_display}")
                    item.uses -= 1
                    if item.uses <= 0:
                        player.inventory.pop(idx)

                elif action == "flee":
                    success = _attempt_flee(player)
                    narrator.narrate_flee(success, player, enemy)
                    if success:
                        return "fled"
                    # Failed flee: enemy still gets its turn this round (fall through)

            else:  # enemy turn — always attacks
                result = _resolve_attack(
                    enemy.name, enemy.attack_bonus, enemy.damage_dice, enemy.damage_bonus,
                    player.name, player.ac, player,
                )
                narrator.narrate_attack(result)

        first_round = False

    # --- Combat resolved ---
    if player.is_alive:
        narrator.narrate_enemy_death(enemy, player)
        player.xp += enemy.xp_reward
        xp_needed = player.xp_to_next_level
        print(f"  +{enemy.xp_reward} XP  (Total: {player.xp}"
              + (f" | {xp_needed} to next level" if xp_needed > 0 else " | MAX LEVEL") + ")")
        _roll_loot(player, enemy)
        if _check_level_up(player):
            old_level = _apply_level_up(player)
            narrator.narrate_level_up(player, old_level)
            print(f"  LEVEL UP! Now Level {player.level}  |  HP {player.hp_display}")
        return "victory"

    narrator.narrate_player_death(enemy, player)
    return "dead"
