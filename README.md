# English Dailize

An AI-powered English vocabulary learning tool with both CLI and Web interfaces.

![CLI Example](static/cli_example.png)

## Features

### Two Learning Modes

**Learn Mode (对话学习)**
- Generates context-rich dialogues with multiple characters (Teacher, Student A, Student B)
- Interactive follow-up questions as the "Asker"
- Great for understanding word usage in real conversations

![Web Learn Mode](static/web_learn_example.png)

**Simple Mode (语感解释)**
- Deep explanation of word essence and nuances
- Covers etymology, core meaning, emotional connotations, and usage scenarios
- Perfect for building intuitive understanding of words

![Web Simple Mode](static/web_simple_example.png)

### Dual Interfaces

**CLI (Command Line Interface)**
- Slash commands (`/learn`, `/simple`, `/history`, `/random`, `/stats`)
- Real-time command completion
- Streaming AI responses
- Rich terminal formatting with speaker color coding

**Web Interface**
- Clean, Claude.ai inspired design
- Resizable sidebar with search
- History management with mode indicators (📚 Learn / 💡 Simple)
- One-click random word learning

### Other Features
- SQLite database for persistent storage
- Multiple AI service support (DeepSeek, OpenAI compatible APIs)
- Learning statistics tracking
- Export word lists to JSON

## Installation

### Prerequisites
- Python 3.10+
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/LeixinSun/DailizeEng.git
   cd DailizeEng/service
   ```

2. Install dependencies:
   ```bash
   uv sync
   ```

3. Configure API:
   ```bash
   cp config.example.json config.json
   ```

   Edit `config.json` with your API key:
   ```json
   {
     "selected_service": "deepseek-chat",
     "services": {
       "deepseek-chat": {
         "base_url": "https://api.deepseek.com/v1",
         "api_key": "YOUR_API_KEY",
         "model": "deepseek-chat"
       }
     }
   }
   ```

## Usage

### CLI

```bash
uv run python -m src.main
```

**Slash Commands:**
| Command | Description |
|---------|-------------|
| `/learn <word>` | Start dialogue learning mode |
| `/simple <word>` | Start simple explanation mode |
| `/random` | Learn a random word |
| `/history` | Browse learning history |
| `/stats` | View learning statistics |
| `/delete <word>` | Delete a word's history |
| `/config` | Switch AI service |
| `/help` | Show all commands |
| `/quit` | Exit the program |

### Web

```bash
uv run python -m src.server
```

Then open http://localhost:8991 in your browser.

## Project Structure

```
service/
├── src/
│   ├── main.py          # CLI entry point
│   ├── server.py        # FastAPI web server
│   ├── database.py      # SQLite database operations
│   ├── ai_client.py     # AI API client with streaming
│   ├── prompt_manager.py # Prompt management
│   ├── config.py        # Configuration loader
│   └── prompts.json     # System prompts
├── static/              # Web frontend assets
├── prompt/              # Reference dialogue examples
└── config.json          # API configuration (git-ignored)
```

## License

MIT
