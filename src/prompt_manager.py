import os

# Assuming the prompt directory is at the same level as src's parent
PROMPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompt")
# Note: The filename has a leading space as per existing structure
DIALOGUE_FILE = os.path.join(PROMPT_DIR, " dialogue.txt")

class PromptManager:
    def __init__(self, dialogue_file_path: str = DIALOGUE_FILE):
        self.dialogue_file_path = dialogue_file_path
        self.example_dialogue = self._load_example_dialogue()

    def _load_example_dialogue(self) -> str:
        if not os.path.exists(self.dialogue_file_path):
            raise FileNotFoundError(f"Dialogue example file not found at {self.dialogue_file_path}")
        
        with open(self.dialogue_file_path, 'r', encoding='utf-8') as f:
            return f.read()

    def construct_prompt(self, target_word: str) -> str:
        return f"""
You are an expert English teacher scriptwriter. Your task is to generate an educational dialogue to teach a specific English word: "{target_word}".

Here is an example structure and style you must follow closely.
The style involves:
1. **Speaker 1**: The main knowledgeable speaker who uses the word initially or explains it.
2. **Speaker 2, 3**: Supporting speakers who ask questions, make comments, or provide alternative perspectives.
3. **Asker**: A learner who doesn't know the word and asks for clarification.
4. **Speaker 4**: A speaker who provides a comprehensive summary or definition at the end.

The goal is for the 'Asker' to successfully learn the word "{target_word}" by the end of the dialogue.

Reference Dialogue Content:
\"\"\"
{self.example_dialogue}
\"\"\"

Please generate a new dialogue for the word "{target_word}" relying on the structure and tone of the example above.
Output ONLY the dialogue text, formatted similarly to the example (e.g. [speaker1]: ...).and do not add any other signs like "*" around the dialogue.just follow the format of the provided example/reference.
"""
