import base64
import os
import time
import tiktoken
from openai import OpenAI
import random


# connection to Open AI API
class OpenAiHandler:

    def __init__(self):
        self.OpenAiClient = OpenAI(
            api_key=os.environ['OPENAI_API_KEY'],
        )

    def generate_AI_response(self, chat_history, max_tokens=1000, temperature=1.01, top_p=1, frequency_penalty=0, presence_penalty=0):
        response = self.OpenAiClient.chat.completions.create(
            model="gpt-4o-mini",
            messages=chat_history,
            temperature=temperature,
            max_tokens=max_tokens,
            top_p=top_p,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty
        )
        return response.choices[0].message.content


# transfer prompts between pipes
class PromptHandler:

    _PREPROMPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preprompts")

    def __init__(self):
        self.preprompt_invent_setting = PromptHandler.get_preprompt("preprompt_invent_setting.txt")
        self.preprompt_invent_enemy = PromptHandler.get_preprompt("preprompt_invent_enemy.txt")
        self.preprompt_shorten_enemy_name = PromptHandler.get_preprompt("preprompt_shorten_enemy_name.txt")
        self.preprompt_build_main_story = PromptHandler.get_preprompt("preprompt_build_main_story.txt")

        self.chat_history = [
            {
                "role": "system",
                "content": self.preprompt_invent_setting
            }
        ]

    @staticmethod
    def get_preprompt(filename):
        path = os.path.join(PromptHandler._PREPROMPTS_DIR, filename)
        with open(path, "r") as f:
            return f.read()

    def reset_chat_history(self, preprompt):
        self.chat_history = [
            {
                "role": "system",
                "content": preprompt
            }
        ]

    def add_to_chat_history(self, message, role):
        self.chat_history.append({
            "role": role,
            "content": message
        })

    def save_chat_history(self):
        current_time = time.strftime("%d.%m.%Y-%Hh%Mm%Ss")
        logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
        os.makedirs(logs_dir, exist_ok=True)
        path = os.path.join(logs_dir, f"chat_history_{current_time}.txt")
        with open(path, "w", encoding="utf-8") as f:
            for item in self.chat_history:
                f.write(f"\n{item['role']}: {item['content']}\n")

    @staticmethod
    def num_tokens_from_string(string: str, encoding_name: str) -> int:
        encoding = tiktoken.get_encoding(encoding_name)
        return len(encoding.encode(string))


# high level generation of settings, pictures, and stories
class Creation_Handler:

    def __init__(self, prompt_handler, openai_handler):
        self.prompt_handler = prompt_handler
        self.openai_handler = openai_handler

    def generate_n_settings(self, number_generated_settings, number_predefined_settings):

        def generate_proposals(n):
            settings = []
            for _ in range(n):
                self.prompt_handler.reset_chat_history(self.prompt_handler.preprompt_invent_setting)
                setting = self.openai_handler.generate_AI_response(
                    self.prompt_handler.chat_history, max_tokens=10, temperature=1.6
                )
                settings.append(setting)
            return settings

        def add_predefined_settings(settings, n):
            predefined = [
                "The magical Castle", "Underwater World", "Medieval Fantasy",
                "Historic Medieval", "Modern City Life", "Pirates",
                "Prehistoric Tribe", "Old Rome", "Sci-Fi on Mars", "1980s Italian Mafia"
            ]
            for _ in range(n):
                settings.append(random.choice(predefined))
            random.shuffle(settings)
            return settings

        def chose_setting(settings):
            print("\nPlease chose a setting from the following list:")
            for i, setting in enumerate(settings):
                print(f"{i}: {setting}")
            while True:
                try:
                    chosen = int(input())
                    if 0 <= chosen < len(settings):
                        return settings[chosen]
                except ValueError:
                    pass
                print("Please enter a valid number.")

        settings = generate_proposals(number_generated_settings)
        settings = add_predefined_settings(settings, number_predefined_settings)
        return chose_setting(settings)

    def generate_main_story(self, chosen_setting):
        # replace on a local copy so the stored preprompt stays reusable
        preprompt = self.prompt_handler.preprompt_build_main_story.replace("[[SETTING]]", chosen_setting)
        self.prompt_handler.reset_chat_history(preprompt)
        return self.openai_handler.generate_AI_response(
            self.prompt_handler.chat_history, max_tokens=80, temperature=1.2
        )

    def generate_enemy(self, setting):
        self.prompt_handler.reset_chat_history(self.prompt_handler.preprompt_invent_enemy)
        self.prompt_handler.chat_history[-1]["content"] += f' "{setting}".'
        return self.openai_handler.generate_AI_response(
            self.prompt_handler.chat_history, max_tokens=15, temperature=1.6
        )

    def generate_enemy_short_name(self, long_name: str) -> str:
        preprompt = self.prompt_handler.preprompt_shorten_enemy_name.replace("[[ENEMY_NAME]]", long_name)
        self.prompt_handler.reset_chat_history(preprompt)
        return self.openai_handler.generate_AI_response(
            self.prompt_handler.chat_history, max_tokens=10, temperature=0.5
        )

    def generate_photo(self, motive, setting, mood, art_style):
        picture_prompt = f"{motive}; {setting} setting that looks {mood}, with a {art_style} art style."
        print(f"\nFull Prompt: {picture_prompt}")

        def generate_image(prompt):
            print("\nGenerating Image...")
            response = self.openai_handler.OpenAiClient.images.generate(
                model="gpt-image-1",
                prompt=prompt,
                size="1024x1024",
                quality="low",
                n=1,
            )
            return response.data[0].b64_json

        def save_image(image_b64):
            images_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
            os.makedirs(images_dir, exist_ok=True)
            safe_name = "".join(c if c.isalnum() else "_" for c in motive[:40]).strip("_").lower()
            file_name = os.path.join(images_dir, f"{safe_name}.jpg")
            if os.path.exists(file_name):
                i = 1
                while os.path.exists(os.path.join(images_dir, f"{safe_name}_{i}.jpg")):
                    i += 1
                file_name = os.path.join(images_dir, f"{safe_name}_{i}.jpg")
            with open(file_name, "wb") as file:
                file.write(base64.b64decode(image_b64))
            print(f"  Image saved: {file_name}")
            return file_name

        image_b64  = generate_image(picture_prompt)
        return save_image(image_b64)


def _save_logs(prompt_handler, narrator):
    """Save both the world-creation chat history and the full game narrative."""
    logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    prompt_handler.save_chat_history()
    narrator.save_log(logs_dir)


def main():
    from character import character_creation
    from world import generate_zone
    from narrator import Narrator
    from combat import combat_loop

    openai_handler   = OpenAiHandler()
    prompt_handler   = PromptHandler()
    creation_handler = Creation_Handler(prompt_handler, openai_handler)

    # --- World creation ---
    chosen_setting = creation_handler.generate_n_settings(3, 1)
    main_story     = creation_handler.generate_main_story(chosen_setting)
    print(f"\n{main_story}\n")

    # --- Character creation ---
    player = character_creation()

    # --- Narrator ---
    narrator = Narrator(openai_handler, chosen_setting, prompt_handler)

    # --- Generate all zones upfront (enemy names via LLM, stats via Python) ---
    print("\nPreparing the world...")
    all_zones = [
        generate_zone(z, player, chosen_setting, creation_handler)
        for z in range(1, 4)
    ]
    print("The world is ready. Your adventure begins.\n")
    input("Press Enter to start...")

    # --- Game loop ---
    for zone_number, zone_rooms in enumerate(all_zones, start=1):
        bar = "=" * 50
        label = "FINAL ZONE" if zone_number == 3 else f"ZONE {zone_number}"
        print(f"\n{bar}\n  {label}\n{bar}")

        for room in zone_rooms:
            narrator.describe_room(room, player, zone_number)

            if room.enemy:
                # Generate image for boss encounters
                if room.enemy.is_boss:
                    creation_handler.generate_photo(
                        room.enemy.name, chosen_setting, "menacing", "photo-realistic"
                    )

                input("Press Enter to engage...")
                outcome = combat_loop(player, room.enemy, narrator)

                if outcome == "dead":
                    print("\n" + "=" * 50)
                    print("  GAME OVER")
                    print("=" * 50)
                    _save_logs(prompt_handler, narrator)
                    return

                if outcome == "fled":
                    print("  You escaped — moving on.")

                # Final boss cleared → victory
                if outcome == "victory" and room.enemy.is_boss and zone_number == 3:
                    narrator.narrate_boss_defeated(room.enemy, main_story, player)
                    print("\n" + "=" * 50)
                    print("  YOU WIN!")
                    print("=" * 50)
                    _save_logs(prompt_handler, narrator)
                    return

            input("\nPress Enter to move on...")

    # Fallback — all zones cleared
    print("\n" + "=" * 50)
    print("  YOU WIN!")
    print("=" * 50)
    _save_logs(prompt_handler, narrator)


if __name__ == "__main__":
    main()
