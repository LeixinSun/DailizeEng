from openai import OpenAI
from typing import Dict, Any, Generator, Callable, Optional

class AIClient:
    def __init__(self, service_config: Dict[str, Any]):
        self.client = OpenAI(
            base_url=service_config.get("base_url"),
            api_key=service_config.get("api_key")
        )
        self.model = service_config.get("model", "gpt-4o")
        self.temperature = service_config.get("temperature", 0.7)

    def generate_dialogue(self, prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant assisting in generating educational English dialogues."},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.temperature
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error generating dialogue: {str(e)}"

    def chat(self, messages: list[Dict[str, str]]) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error generating response: {str(e)}"

    def chat_stream(self, messages: list[Dict[str, str]], on_chunk: Optional[Callable[[str], None]] = None) -> str:
        """
        Stream chat response. Calls on_chunk for each text chunk received.
        Returns the complete response text.
        """
        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                stream=True
            )
            full_response = ""
            for chunk in stream:
                # Check if choices exists and has content
                if chunk.choices and len(chunk.choices) > 0:
                    delta = chunk.choices[0].delta
                    if delta and delta.content:
                        text = delta.content
                        full_response += text
                        if on_chunk:
                            on_chunk(text)
            return full_response
        except Exception as e:
            raise Exception(f"Error generating response: {str(e)}")

    def test_connection(self) -> bool:
        try:
            # Try a very simple, cheap call to verify credentials
            self.client.models.list()
            return True
        except Exception:
            return False
