# English Dailize CLI

A command-line tool for generating and practicing English vocabulary dialogues using AI.

## Overview

English Dailize CLI helps you learn new English words by generating context-rich dialogues. It acts as an interactive tutor, creating a conversation between multiple characters (Teacher, Supporters, Learner) to explain and usage examples for a specific target word.

**Key Features:**
*   **AI-Powered Dialogues:** Generates unique conversations for any word using DeepSeek or OpenAI compatible APIs.
*   **Role-Based Interaction:** clear distinction between teacher, supporters, and the learner.
*   **Interactive Mode:** After the initial dialogue, you can step in as the "Asker" to ask follow-up questions.
*   **History Tracking:** Saves your learning sessions to `history/<word>.txt` so you can review or continue them later.
*   **Rich Terminal UI:** proper color coding using `rich` for distinct speakers and easy readability.

## Installation

### Prerequisites
- Python 3.10 or higher
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Setup

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd service
    ```

2.  **Install dependencies:**
    Using `uv` (faster, recommended):
    ```bash
    uv sync
    ```
    Or using pip:
    ```bash
    pip install -r requirements.txt
    ```
    *(Note: If `requirements.txt` is missing, rely on `pyproject.toml` or install manually: `pip install openai rich`)*

3.  **Configuration:**
    
    The tool requires an API key to access AI services.
    
    1.  Copy the example config:
        ```bash
        cp config.example.json config.json
        ```
    2.  Edit `config.json` and add your API key:
        ```json
        {
          "selected_service": "deepseek-chat",
          "services": {
            "deepseek-chat": {
              "base_url": "https://api.deepseek.com/v1",
              "api_key": "YOUR_ACTUAL_API_KEY",
              "model": "deepseek-chat",
              "temperature": 0.7
            }
          }
        }
        ```
    
    > **Security Note:** `config.json` is git-ignored to protect your keys. Do not commit it.

## Usage

Run the tool using `uv` or python directly.

```bash
# Using uv (recommended)
uv run python -m src.main

# Or using python
python -m src.main
```

### Menu Options

1.  **Start Learning:** Enter a word (e.g., "Serendipity") to generate a dialogue.
2.  **Switch API Service:** Toggle between configured services (e.g., DeepSeek, OpenAI).
3.  **Test API Connection:** Verify your API key and network connection.

### Interactive Session

-   **Initial Dialogue:** The AI generates a conversation explaining the word.
-   **Follow-up:** You automatically enter interactive mode where you play the role of the "Asker". Type questions to get further usage examples or clarifications.
-   **History:** If you search for a word you've learned before, you can:
    1.  View past history.
    2.  Continue the previous conversation.
    3.  Start over fresh.

## Project Structure

-   `src/`: Source code directory.
    -   `main.py`: Entry point and UI logic.
    -   `ai_client.py`: Handles API communication.
    -   `prompt_manager.py`: Manages system prompts and examples.
    -   `config.py`: Configuration loader.
-   `history/`: Stores saved dialogue sessions (auto-generated).
-   `prompt/`: Contains reference dialogue examples.
