import sys
import re
import os
import datetime
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.text import Text
from .config import ConfigLoader
from .prompt_manager import PromptManager
from .ai_client import AIClient
import random

console = Console()

def format_dialogue(text: str) -> Text:
    """
    Parses dialogue text and applies colors to speakers.
    Speaker 4 -> Bold/Bright Cyan/Gold (Most important)
    Speaker 1 -> Blue
    Speaker 2,3 -> Green/Magenta
    Asker -> Transitional (Yellow/Khaki)
    """
    formatted_text = Text()
    lines = text.splitlines()
    
    # Simple regex to identify speaker tags like [speaker1] or [asker]
    speaker_pattern = re.compile(r"^\[(speaker\d+|asker)\]", re.IGNORECASE)
    
    for line in lines:
        match = speaker_pattern.match(line)
        if match:
            role = match.group(1).lower()
            color = "white"
            style = ""
            
            if "speaker4" in role:
                color = "gold1" # Important
                style = "bold"
            elif "speaker1" in role:
                color = "deep_sky_blue1"
            elif "speaker2" in role:
                color = "spring_green2"
            elif "speaker3" in role:
                color = "magenta"
            elif "asker" in role:
                color = "khaki1"
            
            # Combine style and color
            full_style = f"{style} {color}".strip()
            formatted_text.append(line + "\n", style=full_style)
        else:
            formatted_text.append(line + "\n")
            
    return formatted_text

def get_history_file_path(target_word: str) -> str:
    history_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "history")
    os.makedirs(history_dir, exist_ok=True)
    return os.path.join(history_dir, f"{target_word}.txt")

def save_dialogue_to_file(target_word: str, history: list[dict], append: bool = False):
    """
    Saves the conversation history to history/<target_word>.txt
    Excludes System prompts and the initial setup User prompt.
    """
    file_path = get_history_file_path(target_word)
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(f"Word: {target_word}\n")
        f.write(f"Last Updated: {datetime.datetime.now()}\n")
        f.write("-" * 40 + "\n\n")
        
        for msg in history:
            role = msg['role'].upper()
            content = msg['content']
            
            # Skip System prompts
            if role == "SYSTEM": 
                continue 
            
            # Skip the Initial Setup Prompt (heuristic: starts with "Generate the initial dialogue")
            if role == "USER" and content.strip().startswith("Generate the initial dialogue"):
                continue

            f.write(f"[{role}]:\n{content}\n\n")
            
    return file_path

def load_history(target_word: str) -> list[dict]:
    """
    Parses an existing history file to reconstruct message list.
    """
    file_path = get_history_file_path(target_word)
    if not os.path.exists(file_path):
        return []
        
    messages = []
    current_role = None
    current_content = []
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
        
    # Skip header (approx 3 lines) - checks for separator line
    start_idx = 0
    for i, line in enumerate(lines[:10]): # Search first 10 lines
        if line.strip() == "-" * 40:
            start_idx = i + 1
            break
            
    lines = lines[start_idx:]
        
    role_pattern = re.compile(r"^\[(USER|ASSISTANT|SYSTEM)\]:$")
    
    for line in lines:
        line = line.strip()
        match = role_pattern.match(line)
        if match:
            # Save previous message
            if current_role:
                messages.append({"role": current_role.lower(), "content": "\n".join(current_content).strip()})
            
            current_role = match.group(1)
            current_content = []
        else:
            if current_role is not None: # Only append if we are inside a role block
                current_content.append(line)
                
    # Save last message
    if current_role:
        messages.append({"role": current_role.lower(), "content": "\n".join(current_content).strip()})
        
    return messages

def start_learning_session(config_loader: ConfigLoader, prompt_manager: PromptManager):
    target_word = Prompt.ask("[bold green]Enter the word you want to learn[/bold green]").strip()
    if not target_word:
        console.print("[yellow]No word entered.[/yellow]")
        return
        
    file_path = get_history_file_path(target_word)
    messages = []
    
    service_config = config_loader.get_service_config()
    ai_client = AIClient(service_config)

    # Initial System Prompt
    initial_system_prompt = prompt_manager.get_system_role_setup(target_word)
    
    # Setup prompt content for reconstruction
    setup_prompt_content = prompt_manager.get_initial_dialogue_request(target_word)

    # Check for existing history
    if os.path.exists(file_path):
        console.print(f"\n[bold yellow]History found for '{target_word}'![/bold yellow] ({file_path})")
        console.print("1. View History")
        console.print("2. Continue Learning (Incremental)")
        console.print("3. Start Over (Overwrite)")
        
        action = IntPrompt.ask("Choose action", choices=["1", "2", "3"], default=2)
        
        if action == 1:
            loaded_messages = load_history(target_word)
            if loaded_messages:
                full_text = Text()
                for msg in loaded_messages:
                    # Apply Rich Formatting to the content
                    full_text.append(format_dialogue(msg['content']))
                    full_text.append("\n") # Add visual separation
                console.print(Panel(full_text, title=f"History: {target_word}", border_style="green"))
            else:
                console.print("[yellow]History file is empty or invalid.[/yellow]")
            return
            
        elif action == 2:
            try:
                loaded_messages = load_history(target_word)
                if loaded_messages:
                    # Reconstruct full context: System + Setup + History
                    # Note: History now excludes Setup, so we must add it back if we want the AI to know the original instruction.
                    # Although the history has the AI response, so the AI implies the instruction.
                    # But explicit instruction is safer.
                    messages = [
                        {"role": "system", "content": initial_system_prompt},
                        {"role": "user", "content": setup_prompt_content}
                    ] + loaded_messages
                    
                    console.print(f"[green]Successfully loaded {len(loaded_messages)} previous turns.[/green]")
                    # Print last context
                    last_msg = messages[-1]['content']
                    console.print(Panel(format_dialogue(last_msg), title="Last Context", border_style="dim"))
                else:
                    console.print("[yellow]Could not parse history, starting fresh.[/yellow]")
            except Exception as e:
                console.print(f"[red]Error loading history: {e}. Starting fresh.[/red]")
                
        elif action == 3:
            console.print("[yellow]Starting fresh session...[/yellow]")
            # messages remains empty
            
    # Fresh Start Logic
    if not messages:
        messages = [
            {"role": "system", "content": initial_system_prompt},
            {"role": "user", "content": setup_prompt_content}
        ]
        console.print(f"\n[cyan]Generating initial dialogue for:[/cyan] [bold]{target_word}[/bold]...\n")
        try:
            response_text = ai_client.chat(messages)
            messages.append({"role": "assistant", "content": response_text})
            formatted_dialogue = format_dialogue(response_text)
            console.print(Panel(formatted_dialogue, title=f"Dialogue: {target_word}", border_style="green"))
            save_dialogue_to_file(target_word, messages)
        except Exception as e:
            console.print(f"[bold red]An error occurred:[/bold red] {e}")
            return

    # Incremental Loop
    console.print(Panel("[bold yellow]Interactive Mode Active[/bold yellow]\nYou are now the [bold]Asker[/bold]. Type your follow-up questions.\nType 'exit' to return to menu.", border_style="yellow"))

    while True:
        user_input = Prompt.ask("[bold khaki1]Asker (You)[/bold khaki1]")
        
        if user_input.lower() in ('exit', 'quit', 'menu'):
            break
        
        messages.append({"role": "user", "content": f"[Asker]: {user_input}"})
        
        with console.status("[bold blue]Thinking...[/bold blue]"):
            try:
                ai_response = ai_client.chat(messages)
                messages.append({"role": "assistant", "content": ai_response})
                formatted_response = format_dialogue(ai_response)
                console.print(formatted_response)
                save_dialogue_to_file(target_word, messages)
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")


def start_random_session(config_loader: ConfigLoader, prompt_manager: PromptManager):
    service_config = config_loader.get_service_config()
    ai_client = AIClient(service_config)
    
    console.print(Panel("[bold cyan]Random Mode Initiated[/bold cyan]\nSelecting a practical, idiomatic word for you...", border_style="cyan"))

    with console.status("[bold blue]Consulting the English Experts...[/bold blue]"):
        try:
            random_prompt = prompt_manager.construct_random_word_prompt()
            # We use a temporary messages list to get the initial random generation
            temp_messages = [{"role": "user", "content": random_prompt}]
            response_text = ai_client.chat(temp_messages)
        except Exception as e:
            console.print(f"[bold red]Error generating random session:[/bold red] {e}")
            return

    # Parse response to find TARGET_WORD
    # Expected format:
    # TARGET_WORD: <word>
    # <Dialogue>
    
    lines = response_text.splitlines()
    target_word = None
    dialogue_lines = []
    
    for line in lines:
        if line.strip().upper().startswith("TARGET_WORD:"):
            target_word = line.split(":", 1)[1].strip()
        else:
            dialogue_lines.append(line)
            
    if not target_word:
        # Fallback if AI didn't follow format strictly
        console.print("[yellow]Could not detect target word clearly from AI response. Treating entire response as dialogue.[/yellow]")
        target_word = "Unknown_Random_Word"
        dialogue_text = response_text
    else:
        dialogue_text = "\n".join(dialogue_lines).strip()

    console.print(f"\n[bold green]Selected Word:[/bold green] [bold underline]{target_word}[/bold underline]\n")
    
    # Format and show dialogue
    formatted_dialogue = format_dialogue(dialogue_text)
    console.print(Panel(formatted_dialogue, title=f"Dialogue: {target_word}", border_style="green"))

    # Construct the message history as if it was a normal session
    # We need to synthesize a system prompt and user history to make sense for future context
    
    initial_system_prompt = prompt_manager.get_system_role_setup(target_word)
    
    # We reconstruct the "history" so the AI knows what happened.
    messages = [
        {"role": "system", "content": initial_system_prompt},
        # We simulate that the user asked for this specific word to keep context consistent
        {"role": "user", "content": f"Generate an educational dialogue for the word '{target_word}'."},
        {"role": "assistant", "content": dialogue_text}
    ]
    
    save_dialogue_to_file(target_word, messages)
    
    # Enter interactive loop (shared logic could be refactored, but copying for simplicity/independence)
    console.print(Panel("[bold yellow]Interactive Mode Active[/bold yellow]\nYou are now the [bold]Asker[/bold]. Type your follow-up questions.\nType 'exit' to return to menu.", border_style="yellow"))

    while True:
        user_input = Prompt.ask("[bold khaki1]Asker (You)[/bold khaki1]")
        
        if user_input.lower() in ('exit', 'quit', 'menu'):
            break
        
        messages.append({"role": "user", "content": f"[Asker]: {user_input}"})
        
        with console.status("[bold blue]Thinking...[/bold blue]"):
            try:
                ai_response = ai_client.chat(messages)
                messages.append({"role": "assistant", "content": ai_response})
                formatted_response = format_dialogue(ai_response)
                console.print(formatted_response)
                save_dialogue_to_file(target_word, messages)
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")


def show_random_history_review():
    history_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "history")
    
    if not os.path.exists(history_dir):
        console.print("[yellow]No history directory found. Start learning first![/yellow]")
        return
        
    all_files = [f for f in os.listdir(history_dir) if f.endswith(".txt")]
    
    if not all_files:
        console.print("[yellow]No history files found. Start learning first![/yellow]")
        return
        
    # Get random sample (up to 5)
    sample_size = min(len(all_files), 5)
    random_files = random.sample(all_files, sample_size)
    
    words = [f.replace(".txt", "") for f in random_files]
    
    console.print(Panel(f"[bold cyan]Surprise Review Time![/bold cyan]\nHere are {len(words)} words from your past studies:", border_style="cyan"))
    
    for idx, word in enumerate(words, 1):
        console.print(f"{idx}. [bold green]{word}[/bold green]")
        
    console.print("\n[dim]Tip: Enter one of these words in 'Start Learning' to review the dialogue![/dim]\n")
    Prompt.ask("[bold]Press Enter to return to menu[/bold]")


def main_menu(config_loader: ConfigLoader, prompt_manager: PromptManager):
    while True:
        try:
            active_service = config_loader.get_active_service_name()
        except:
            active_service = "Unknown"

        console.print(Panel(f"[bold blue]English Dailize CLI[/bold blue]\nActive Service: [bold green]{active_service}[/bold green]", border_style="blue"))
        
        console.print("1. Start Learning (Enter Word)")
        console.print("2. Random Mode (Surprise Me)")
        console.print("3. Review: Random 5 Words (History)")
        console.print("4. Switch API Service")
        console.print("5. Test API Connection")
        console.print("6. Exit")
        
        choice = IntPrompt.ask("Select an option", choices=["1", "2", "3", "4", "5", "6"], default=1)
        
        if choice == 1:
            start_learning_session(config_loader, prompt_manager)

        elif choice == 2:
            start_random_session(config_loader, prompt_manager)
                
        elif choice == 3:
            show_random_history_review()
            
        elif choice == 4:
            services = config_loader.get_available_services()
            console.print("\n[bold]Available Services:[/bold]")
            for idx, s in enumerate(services, 1):
                console.print(f"{idx}. {s}")
            s_choice = IntPrompt.ask("Select service", choices=[str(i) for i in range(1, len(services)+1)])
            try:
                config_loader.set_active_service(services[s_choice - 1])
                console.print(f"[green]Switched.[/green]")
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                
        elif choice == 5:
            service_config = config_loader.get_service_config()
            ai_client = AIClient(service_config)
            console.print(f"\n[cyan]Testing connection...[/cyan]")
            if ai_client.test_connection():
                console.print(f"[bold green]Connection Successful![/bold green]")
            else:
                console.print(f"[bold red]Connection Failed![/bold red]")
                
        elif choice == 6:
            console.print("[yellow]Goodbye![/yellow]")
            sys.exit(0)
            
        console.print("\n")


def main():
    try:
        config_loader = ConfigLoader()
        prompt_manager = PromptManager()
    except Exception as e:
        console.print(f"[bold red]Initialization Error:[/bold red] {e}")
        sys.exit(1)

    main_menu(config_loader, prompt_manager)

if __name__ == "__main__":
    main()
