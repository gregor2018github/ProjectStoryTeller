import random


def roll(n: int, sides: int) -> int:
    """Roll n dice with the given number of sides and return the total."""
    return sum(random.randint(1, sides) for _ in range(n))


def roll_d4() -> int:
    return roll(1, 4)

def roll_d6() -> int:
    return roll(1, 6)

def roll_d8() -> int:
    return roll(1, 8)

def roll_d10() -> int:
    return roll(1, 10)

def roll_d12() -> int:
    return roll(1, 12)

def roll_d20() -> int:
    return roll(1, 20)


def roll_advantage() -> int:
    """Roll two d20 and return the higher result."""
    return max(roll_d20(), roll_d20())


def roll_disadvantage() -> int:
    """Roll two d20 and return the lower result."""
    return min(roll_d20(), roll_d20())


def is_critical_hit(roll_result: int) -> bool:
    """Natural 20 = critical hit (double damage dice)."""
    return roll_result == 20


def is_fumble(roll_result: int) -> bool:
    """Natural 1 = automatic miss."""
    return roll_result == 1


def roll_stat() -> int:
    """Roll 4d6 and drop the lowest die — standard DnD stat generation."""
    dice = [roll_d6() for _ in range(4)]
    return sum(sorted(dice)[1:])


def stat_modifier(stat: int) -> int:
    """Convert a stat value (3–18) to its DnD modifier."""
    return (stat - 10) // 2


def parse_damage_dice(dice_string: str) -> int:
    """Parse and roll a damage expression like '1d8' or '2d6'."""
    n, sides = dice_string.lower().split("d")
    return roll(int(n), int(sides))


def parse_damage_dice_doubled(dice_string: str) -> int:
    """Roll doubled damage dice for a critical hit (e.g. '1d8' becomes 2d8)."""
    n, sides = dice_string.lower().split("d")
    return roll(int(n) * 2, int(sides))
