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

- [x] **Identify which model strings are hardcoded in source**
- [x] **Replace chat model**: swapped to `gpt-4o-mini`
- [x] **Replace image model**: swapped to `gpt-image-1` (low quality, ~$0.011/image)
- [x] **Write the main game loop** — full DnD-style action adventure implemented across Phases 1–4

## Medium Priority

- [x] **Wire up preprompts to API calls** — all preprompts wired; `[[SETTING]]` placeholder used consistently
- [x] **Add a `.env` file / document API key setup** — `.env.example` added
- [x] **Create `requirements.txt`** — added (`openai>=1.99.6`, `tiktoken>=0.11.0`)

## Low Priority

- [x] **Decide on image resolution** — `1024x1024` with `quality=low` (~$0.011/image)
- [x] **Clean up `test_lab.py`** — deleted; functionality fully absorbed into `StoryTeller.py`
- [x] **Add `.gitignore`** — covers venv, images/, logs/, __pycache__, .env
