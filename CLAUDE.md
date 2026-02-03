# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

English Dailize is an AI-powered English vocabulary learning tool that generates educational dialogues with multiple speakers (Teacher, Supporters, Learner) to teach words in context. It supports both CLI and web interfaces.

## Commands

```bash
# Install dependencies
uv sync

# Run CLI application
uv run python -m src.main

# Quick start - learn a specific word directly (dialogue mode)
uv run python -m src.main "serendipity"

# Simple learn mode - deep explanation of word essence (语感解释)
uv run python -m src.main --simple "bear"
uv run python -m src.main -S "term"

# Random mode - AI picks a word for you
uv run python -m src.main --random

# Show learning statistics
uv run python -m src.main --stats

# Run web server (FastAPI on port 8991)
uv run python -m src.server
```

### Main Menu Commands
- `/learn` - Start learning (dialogue mode with multiple speakers)
- `/simple` - Simple learn - deep explanation of word essence (语感解释)
- `/random` - Random mode - AI picks a word
- `/browse` - Browse history
- `/stats` - Show learning statistics
- `/service` - Switch API service
- `/test` - Test API connection
- `/clear` - Clear screen
- `/exit` - Exit program

### Interactive Commands (during learning session)
- `/help` - Show available commands
- `/history` - View full dialogue for current word
- `/save` - Manually save the dialogue
- `/new` - Switch to learning a new word
- `/clear` - Clear screen
- `/exit` - Return to main menu

Type `/` to see all available commands. Partial input shows matching suggestions (e.g., `/le` shows `/learn`).

## Architecture

The application has two entry points sharing the same core modules:

- **CLI** (`src/main.py`): Interactive terminal UI using Rich library
- **Web API** (`src/server.py`): FastAPI server serving REST endpoints and static files

### Core Modules

- `src/config.py` - `ConfigLoader` class manages `config.json` for API service configuration (supports multiple OpenAI-compatible services like DeepSeek, OpenAI)
- `src/ai_client.py` - `AIClient` wraps OpenAI SDK for chat completions (supports streaming)
- `src/prompt_manager.py` - `PromptManager` loads prompts from `src/prompts.json` and example dialogue from `prompt/ dialogue.txt`
- `src/database.py` - SQLite database for storing learning history

### Database Schema

Data is stored in `english_dailize.db` (SQLite):

- **words** table: `id`, `word`, `mode` (learn/simple), `created_at`, `updated_at`
- **messages** table: `id`, `word_id`, `role`, `content`, `created_at`

### Data Flow

1. User provides a target word
2. `PromptManager` constructs system prompt and initial dialogue request using templates from `prompts.json`
3. `AIClient` sends messages to configured LLM service
4. Response is formatted with speaker colors (CLI) or returned as JSON (API)
5. Conversation history saved to SQLite database via `database.py`

### Key Patterns

- Dialogue format uses speaker tags: `[speaker1]`, `[speaker2]`, `[speaker3]`, `[speaker4]`, `[asker]`
- Learn mode and Simple mode histories are stored separately (different `mode` values in database)
- System prompts and setup prompts are excluded from storage; re-injected when continuing sessions
- Config changes persist to `config.json` immediately via `ConfigLoader._save_config()`

## Configuration

Copy `config.example.json` to `config.json` and add your API key. The `config.json` file is gitignored.
