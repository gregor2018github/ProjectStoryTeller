# TODO

## API Status (tested 2026-03-07)
- `gpt-3.5-turbo` — still works, but outdated and more expensive than better alternatives
- `gpt-4o-mini` — works, significantly cheaper and smarter than gpt-3.5-turbo → **replace gpt-3.5-turbo with this**
- `dall-e-2` — still works, but **deprecated, end-of-life May 12 2026**
- `dall-e-3` — still works, but **deprecated, end-of-life May 12 2026**
- `gpt-image-1` — current replacement for both DALL-E models
- OpenAI SDK: `openai==1.99.6` — already current, no update needed

### Image model pricing (per image)
| Model | Resolution | Quality | Price |
|---|---|---|---|
| dall-e-2 | 256×256 | — | ~$0.016 |
| dall-e-2 | 1024×1024 | — | ~$0.020 |
| dall-e-3 | 1024×1024 | Standard | $0.040 |
| dall-e-3 | 1024×1024 | HD | $0.080 |
| dall-e-3 | 1024×1792 | Standard | $0.080 |
| **gpt-image-1** | 1024×1024 | **Low** | **~$0.011** |
| gpt-image-1 | 1024×1024 | Medium | ~$0.042 |
| gpt-image-1 | 1024×1024 | High | ~$0.167 |

---

## High Priority

- [ ] **Identify which model strings are hardcoded in source** — the project was started ~2024, likely uses `gpt-3.5-turbo` and/or `dall-e-2`. Find all occurrences and update.
- [ ] **Replace chat model**: swap any `gpt-3.5-turbo` / `gpt-4` references with `gpt-4o-mini` (same cost tier, better output)
- [ ] **Replace image model**: swap `dall-e-2`/`dall-e-3` with `gpt-image-1` — both DALL-E models are deprecated (EOL May 12 2026). Use `low` quality for cheapest option (~$0.011/image), `medium` for balanced (~$0.042/image)
- [ ] **Write the main game loop** — `test_lab.py` is just a throwaway utility. The actual game entry point doesn't exist yet. Build it using the preprompts in `preprompts/`.

## Medium Priority

- [ ] **Wire up preprompts to API calls** — `preprompt_invent_enemy.txt` ends mid-sentence (the `[[SETTING]]` value needs to be appended at runtime, not substituted inline). Decide on a consistent placeholder strategy.
- [ ] **Add a `.env` file / document API key setup** — `OPENAI_API_KEY` is currently expected as an environment variable. Add a `.env.example` so this is clear to future contributors.
- [ ] **Create `requirements.txt`** — no dependency file exists. Run `pip freeze > requirements.txt` (filtered to project deps, not the full venv dump).

## Low Priority

- [ ] **Decide on image resolution** — `gpt-image-1` supports `1024x1024`, `1024x1536`, `1536x1024`, `auto`. Pick a standard for the game.
- [ ] **Clean up `test_lab.py`** — either integrate the `save_image()` utility into the main codebase or delete the file once real code exists.
- [ ] **Add `.gitignore`** — generated images (`generated_picture*.jpg`) and the `story_envi/` venv are not ignored at the repo root level.
