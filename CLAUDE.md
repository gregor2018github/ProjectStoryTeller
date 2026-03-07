# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ProjectStory is an AI-powered text-based game generator. It uses the OpenAI API (GPT + DALL-E) to dynamically generate game settings, enemies, background stories, and images. The project is in early development.

## Environment Setup

- Virtual environment: `story_envi/` (Python 3.13.3)
- Activate: `source story_envi/Scripts/activate` (bash) or `story_envi\Scripts\activate` (Windows cmd)
- Key packages: `openai`, `requests`, `tiktoken`, `tqdm`, `colorama`, `httpx`

To install dependencies into the venv:
```bash
story_envi/Scripts/pip install <package>
```

## Running Code

```bash
story_envi/Scripts/python test_lab.py
```

## Architecture

### Preprompts (`preprompts/`)

Prompt templates sent to the OpenAI Chat API to generate game content. The `[[SETTING]]` placeholder is substituted at runtime:

- `preprompt_invent_setting.txt` — asks the AI to choose a game setting (e.g., Medieval Fantasy, Pirates)
- `preprompt_invent_enemy.txt` — asks the AI to invent an enemy for the current setting; ends mid-sentence expecting `[[SETTING]]` to be appended
- `preprompt_build_main_story.txt` — asks the AI to generate a short background story (<70 words) using `[[SETTING]]`

### Image Handling (`test_lab.py`)

`save_image(url)` downloads a DALL-E generated image URL and saves it locally as `generated_picture.jpg`, auto-incrementing the filename (`generated_picture_1.jpg`, `generated_picture_2.jpg`, ...) to avoid overwrites.
