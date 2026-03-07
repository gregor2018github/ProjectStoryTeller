import os
import time
from models import Player, Enemy, Room


class Narrator:
    """
    Builds structured fact blocks and calls the LLM to narrate them.
    Every call is stateless: fresh system+user pair, no conversation history.
    The LLM receives hard facts and is only allowed to colour them with prose.
    """

    def __init__(self, openai_handler, setting: str, prompt_handler):
        self.openai_handler = openai_handler
        self.setting = setting
        base = prompt_handler.get_preprompt("preprompt_narrator.txt")
        self.system_prompt = base.replace("[[SETTING]]", setting)
        self._log: list[str] = []           # accumulates every narrated line

    def _narrate(self, fact_block: str, max_tokens: int = 120, temperature: float = 0.85) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user",   "content": fact_block},
        ]
        text = self.openai_handler.generate_AI_response(
            messages, max_tokens=max_tokens, temperature=temperature
        )
        print(f"\n{text}\n")
        self._log.append(text)
        return text

    # ------------------------------------------------------------------
    # Exploration
    # ------------------------------------------------------------------

    def describe_room(self, room: Room, player: Player, zone: int):
        enemy_line = (
            f"An enemy is present: {room.enemy.name}."
            if room.enemy else "The area appears safe."
        )
        fact = (
            f"GAME STATE:\n"
            f"Zone {zone} | Setting: {self.setting}\n"
            f"Player: {player.name} ({player.class_name}) HP {player.hp_display}\n"
            f"{enemy_line}\n"
            f"Task: Describe the location in 2-3 sentences. Establish atmosphere "
            f"and hint at danger if an enemy is present."
        )
        self._narrate(fact, max_tokens=120)

    # ------------------------------------------------------------------
    # Combat events
    # ------------------------------------------------------------------

    def narrate_combat_start(self, enemy: Enemy, player: Player):
        rank = "a fearsome boss" if enemy.is_boss else "an enemy"
        fact = (
            f"GAME STATE:\n"
            f"Player: {player.name} ({player.class_name}) HP {player.hp_display} | AC {player.ac}\n"
            f"Enemy encountered: {enemy.name} — {rank} | HP {enemy.hp_display} | AC {enemy.ac}\n"
            f"Task: Describe the enemy's appearance and the tension as combat begins. 2-3 sentences."
        )
        self._narrate(fact, max_tokens=100)

    def narrate_attack(self, result: dict):
        if result["is_fumble"]:
            outcome = "FUMBLE — automatic miss, attack goes wide"
        elif result["is_crit"]:
            outcome = f"CRITICAL HIT — dealt {result['damage']} damage (double dice)"
        elif result["is_hit"]:
            outcome = f"HIT — dealt {result['damage']} damage"
        else:
            outcome = f"MISS — rolled {result['total_roll']} vs AC {result['defender_ac']}"

        hp_after = result["defender_hp_after"]
        max_hp   = result["defender_max_hp"]
        if hp_after <= 0:
            defender_status = "dead"
        elif hp_after < max_hp // 3:
            defender_status = f"HP {hp_after}/{max_hp} — critically wounded"
        elif hp_after < max_hp * 2 // 3:
            defender_status = f"HP {hp_after}/{max_hp} — wounded"
        else:
            defender_status = f"HP {hp_after}/{max_hp} — lightly hurt"

        fact = (
            f"GAME STATE:\n"
            f"Attacker: {result['attacker_name']} | "
            f"Defender: {result['defender_name']} | AC {result['defender_ac']}\n"
            f"Roll: {result['roll']} + {result['attack_bonus']} = {result['total_roll']} | {outcome}\n"
            f"Defender status: {defender_status}\n"
            f"Task: Narrate this exchange in 2 sentences. Do not alter numbers or outcome."
        )
        self._narrate(fact, max_tokens=90)

    def narrate_spell(self, player: Player, enemy: Enemy, damage: int):
        status = "dead" if enemy.current_hp <= 0 else f"HP {enemy.hp_display}"
        fact = (
            f"GAME STATE:\n"
            f"{player.name} cast a spell — auto-hit, bypassed AC, dealt {damage} damage\n"
            f"Target: {enemy.name} | Status after: {status}\n"
            f"Task: Narrate the spell and its impact in 2 sentences."
        )
        self._narrate(fact, max_tokens=80)

    def narrate_flee(self, success: bool, player: Player, enemy: Enemy):
        outcome = "SUCCESS — escaped" if success else "FAILED — could not escape"
        fact = (
            f"GAME STATE:\n"
            f"{player.name} attempted to flee from {enemy.name} — {outcome}\n"
            f"Task: Narrate the escape attempt in 1-2 sentences."
        )
        self._narrate(fact, max_tokens=70)

    def narrate_enemy_death(self, enemy: Enemy, player: Player):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} has defeated {enemy.name}\n"
            f"Reward: {enemy.xp_reward} XP awarded\n"
            f"Task: Describe the enemy's defeat in 2 sentences."
        )
        self._narrate(fact, max_tokens=80)

    def narrate_player_death(self, enemy: Enemy, player: Player):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} the {player.class_name} has been slain by {enemy.name}\n"
            f"HP reached 0. The adventure ends here.\n"
            f"Task: Write a dramatic, conclusive death scene in 2-3 sentences."
        )
        self._narrate(fact, max_tokens=120)

    def narrate_level_up(self, player: Player, old_level: int):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} levelled up: Level {old_level} → Level {player.level}\n"
            f"New HP: {player.hp_display}\n"
            f"Task: Write a short triumphant level-up moment in 1-2 sentences."
        )
        self._narrate(fact, max_tokens=70)

    def save_log(self, logs_dir: str) -> None:
        """Write every narrated line to a timestamped file in logs_dir."""
        os.makedirs(logs_dir, exist_ok=True)
        current_time = time.strftime("%d.%m.%Y-%Hh%Mm%Ss")
        path = os.path.join(logs_dir, f"game_narrative_{current_time}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"Setting: {self.setting}\n\n")
            f.write("\n\n---\n\n".join(self._log))
        print(f"\n  Game narrative saved to {path}")

    def narrate_boss_defeated(self, enemy: Enemy, main_story: str, player: Player):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} has defeated the final boss: {enemy.name}\n"
            f"Story context: {main_story}\n"
            f"Task: Write a victorious, conclusive ending in 3 sentences."
        )
        self._narrate(fact, max_tokens=150)
