import os
import time
import tiktoken
from openai import OpenAI
import random
import requests

# connection to Open AI API
class OpenAiHandler:

    def __init__(self):
        self.OpenAiClient = OpenAI(
            api_key=os.environ['OPENAI_API_KEY'],
        )

    def generate_AI_response(self, chat_history, client, max_tokens=1000, temperature=1.01, top_p=1, frequency_penalty=0, presence_penalty=0):
        # create a completion of the existing conversation
        response = client.chat.completions.create(
        model="gpt-4o-mini", #gpt-3.5-turbo-1106 ; gpt-3.5-turbo-16k ; gpt-3.5-turbo; gpt-4o-mini
        messages=chat_history,
        temperature=temperature,
        max_tokens=max_tokens,
        top_p=top_p,
        frequency_penalty=frequency_penalty,
        presence_penalty=presence_penalty
        )

        response_message = response.choices[0].message.content 

        return response_message

# transfer prompts between pipes
class PromptHandler:

    def __init__(self):
        # read in all the preprompt files
        self.preprompt_invent_setting = PromptHandler.get_preprompt("preprompt_invent_setting.txt")
        self.preprompt_invent_enemy = PromptHandler.get_preprompt("preprompt_invent_enemy.txt")
        self.preprompt_build_main_story = PromptHandler.get_preprompt("preprompt_build_main_story.txt")

        # globally accessible chat history
        self.chat_history = [
            {
                "role": "system",
                "content": self.preprompt_invent_setting
            }
        ]

    def get_preprompt(path):
        cwd = os.getcwd()
        prompt_path = os.path.join(cwd, "preprompts")
        os.chdir(prompt_path)
        # load the preprompt from the external file
        with open(path, "r") as f:
            preprompt = f.read()
        os.chdir(cwd)
        return preprompt
        
    def reset_chat_history(preprompt):

        # reset the chat history
        prompt_handler.chat_history = [
            {
                "role": "system",
                "content": preprompt
            }
        ]
    
    def add_to_chat_history(message, role):
        prompt_handler.chat_history.append({
            "role": role,
            "content": message
        })

    # save current message stream to a txt file, give it the current date and time as name
    def save_chat_history(chat_history):
        current_time = time.strftime("%d.%m.%Y-%Hh%Mm%Ss")

        # get current working directory
        cwd = os.getcwd()
        # go to subdirectory /logs
        subdirectory = "logs"
        path = os.path.join(cwd, subdirectory)
        os.chdir(path)

        # save as txt file in utf8 for compatibility with other languages
        with open(f"chat_history_{current_time}.txt", "w", encoding="utf-8") as f:
            #transform list of dictionaries into string
            chat_history_string = ""
            for item in chat_history:
                role = item["role"]
                text = item["content"]
                chat_history_string += f"\n{role}: {text}\n"
            f.write(chat_history_string)
            
        # go back to cwd
        os.chdir(cwd)
    
    # count the number of tokens in a string
    def num_tokens_from_string(string: str, encoding_name: str) -> int:
        encoding = tiktoken.get_encoding(encoding_name)
        num_tokens = len(encoding.encode(string))
        return num_tokens

# high level generation of settings, pictures, and stories
class Creation_Handler:
    def __init__(self, prompt_handler, openai_handler):
        self.prompt_handler = prompt_handler
        self.openai_handler = openai_handler

    # generate a general setting for the story and world
    def generate_n_settings(self, number_generated_settings, number_predefined_settings):

        # generate n settings
        def generate_proposals(number_generated_settings):
            settings = []
            for i in range(number_generated_settings):
                PromptHandler.reset_chat_history(prompt_handler.preprompt_invent_setting)
                setting = self.openai_handler.generate_AI_response(self.prompt_handler.chat_history, self.openai_handler.OpenAiClient, max_tokens=10, temperature=1.6, top_p=1, frequency_penalty=0, presence_penalty=0)
                settings.append(setting)
            return settings
        
        def add_predefined_settings(settings, number_predefined_settings):
            predefined_settings = ["The magical Castle", "Underwater World", "Medieval Fantasy", "Historic Medieval", "Modern City Life", "Pirates", "Prehistoric Tribe", "Old Rome", "Sci-Fi on Mars", "1980s Italian Mafia"]

            for i in range(number_predefined_settings):
                settings.append(random.choice(predefined_settings))
            # shuffle and return the list
            random.shuffle(settings)
            return settings
    
        # chose a setting from a list of settings
        def chose_setting(settings):
            # ask the user to chose a with input(), user types a number, if error, ask again
            print(f"\nPlease chose a setting from the following list:")
            for i, setting in enumerate(settings):
                print(f"{i}: {setting}")
            chosen_setting = input()
            # check if the input is a number and in the range of the list
            try:
                chosen_setting = int(chosen_setting)
                if chosen_setting < 0 or chosen_setting >= len(settings):
                    raise ValueError
            except ValueError:
                print("Please enter a valid number.")
                chosen_setting = input()
            return settings[chosen_setting]
        
        # generate and chose settings
        settings = generate_proposals(number_generated_settings)
        settings = add_predefined_settings(settings, number_predefined_settings)
        chosen_setting = chose_setting(settings)
        return chosen_setting
    
    # generate basic story of the game
    def generate_main_story(self, chosen_setting):
        # placeholder [[SETTING]] in the preprompt must be replaced with the setting
        prompt_handler.preprompt_build_main_story = prompt_handler.preprompt_build_main_story.replace("[[SETTING]]", chosen_setting)
        PromptHandler.reset_chat_history(prompt_handler.preprompt_build_main_story)
        main_story = self.openai_handler.generate_AI_response(prompt_handler.chat_history, self.openai_handler.OpenAiClient, max_tokens=80, temperature=1.2, top_p=1, frequency_penalty=0, presence_penalty=0)
        return main_story

    # generate an enemy, based on the setting
    def generate_enemy(self, setting):
        PromptHandler.reset_chat_history(prompt_handler.preprompt_invent_enemy)
        # add the setting to the chat history as the last word like ' "SETTING".'
        prompt_handler.chat_history[-1]["content"] += f' "{setting}".'
        enemy = self.openai_handler.generate_AI_response(prompt_handler.chat_history, self.openai_handler.OpenAiClient, max_tokens=15, temperature=1.6, top_p=1, frequency_penalty=0, presence_penalty=0)
        return enemy
    
    
    def generate_photo(self, motive, setting, mood, art_style):
        def generate_prompt():
            picture_prompt = f"{motive}; {setting} setting that looks {mood}, with a {art_style} art style."
            return picture_prompt
        
        def generate_image(prompt):
            print("\nGenerating Image...")
            response = openai_handler.OpenAiClient.images.generate(
            model="dall-e-3",
            prompt = prompt,
            size="1024x1024",
            quality="standard",
            n=1,
            )

            image_url = response.data[0].url
            print(f"\nImage Link: {image_url}")
            return image_url

        def save_image(image_url):
            # Download the image
            response = requests.get(image_url)

            # Save the image to a file
            # check if file generated_picture.jpg already exists, if yes, save the new image as generated_picture_1.jpg
            # loop until a file name is found that does not exist
            file_name = "generated_picture.jpg"
            if os.path.exists(file_name):
                i = 1
                while os.path.exists(f"generated_picture_{i}.jpg"):
                    i += 1
                file_name = f"generated_picture_{i}.jpg"

            with open(file_name, "wb") as file:
                file.write(response.content)

        # form a prompt, create and save the image
        picture_prompt = generate_prompt()
        print(f"\nFull Prompt: {picture_prompt}")
        #image_url = generate_image(picture_prompt)
        #save_image(image_url)


def main():
    # start the OpenAI handler
    global openai_handler
    openai_handler = OpenAiHandler()

    # start the prompt handler
    global prompt_handler
    prompt_handler = PromptHandler()

    # start the creation handler
    global creation_handler
    creation_handler = Creation_Handler(prompt_handler, openai_handler)

    # generate a setting
    chosen_setting = creation_handler.generate_n_settings(3, 1)

    # generate the main story
    main_story = creation_handler.generate_main_story(chosen_setting)
    print(f"\nMain Story: {main_story}\n")

    # generate an enemy
    enemy = creation_handler.generate_enemy(chosen_setting)
    print(f"\nEnemy: {enemy}\n")

    # generate a photo of the enemy
    creation_handler.generate_photo(motive=enemy, setting=chosen_setting, mood="intense", art_style="photo-realistic")

if __name__ == "__main__":
    main()