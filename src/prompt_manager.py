import os
import json

# Assuming the prompt directory is at the same level as src's parent
PROMPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompt")
# Note: The filename has a leading space as per existing structure
DIALOGUE_FILE = os.path.join(PROMPT_DIR, " dialogue.txt")
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPTS_JSON_FILE = os.path.join(SRC_DIR, "prompts.json")

class PromptManager:
    def __init__(self, dialogue_file_path: str = DIALOGUE_FILE, prompts_file_path: str = PROMPTS_JSON_FILE):
        self.dialogue_file_path = dialogue_file_path
        self.prompts_file_path = prompts_file_path
        self.example_dialogue = self._load_example_dialogue()
        self.prompts = self._load_prompts()

    def _load_example_dialogue(self) -> str:
        if not os.path.exists(self.dialogue_file_path):
            raise FileNotFoundError(f"Dialogue example file not found at {self.dialogue_file_path}")

        with open(self.dialogue_file_path, 'r', encoding='utf-8') as f:
            return f.read()

    def _load_prompts(self) -> dict:
        if not os.path.exists(self.prompts_file_path):
            raise FileNotFoundError(f"Prompts file not found at {self.prompts_file_path}")

        with open(self.prompts_file_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def get_system_role_setup(self, target_word: str) -> str:
        return self.prompts["system_role_setup"].format(target_word=target_word)

    def get_initial_dialogue_request(self, target_word: str) -> str:
        return self.prompts["initial_dialogue_request"].format(
            target_word=target_word,
            example_dialogue=self.example_dialogue
        )

    def construct_prompt(self, target_word: str) -> str:
        return self.prompts["standard_dialogue_prompt"].format(
            target_word=target_word,
            example_dialogue=self.example_dialogue
        )

    def construct_random_word_prompt(self) -> str:
        return self.prompts["random_word_prompt"].format(
            example_dialogue=self.example_dialogue
        )

    def get_simple_learn_system(self) -> str:
        """Get system prompt for simple learn mode."""
        return self.prompts["simple_learn_system"]

    def get_simple_learn_prompt(self, target_word: str) -> str:
        """Get user prompt for simple learn mode."""
        return self.prompts["simple_learn_prompt"].format(target_word=target_word)
