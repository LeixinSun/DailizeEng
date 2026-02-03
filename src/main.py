import sys
import re
import os
import datetime
import argparse
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.text import Text
from rich.table import Table
from rich.live import Live
from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.styles import Style as PTStyle
from .config import ConfigLoader
from .prompt_manager import PromptManager
from .ai_client import AIClient
from . import database as db
import random

console = Console()

# Speaker name mapping for better readability
SPEAKER_NAMES = {
    "speaker1": "Teacher",
    "speaker2": "Student A",
    "speaker3": "Student B",
    "speaker4": "Summary",
    "asker": "You"
}

SPEAKER_COLORS = {
    "speaker1": "deep_sky_blue1",
    "speaker2": "spring_green2",
    "speaker3": "magenta",
    "speaker4": "gold1",
    "asker": "khaki1"
}

# Slash commands definition
SLASH_COMMANDS = {
    "/help": "Show available commands",
    "/history": "View full dialogue for current word",
    "/save": "Manually save the dialogue",
    "/new": "Switch to learning a new word",
    "/clear": "Clear the screen",
    "/exit": "Return to main menu",
}

MENU_COMMANDS = {
    "/learn": "Start learning a specific word (dialogue mode)",
    "/simple": "Simple learn - deep explanation of word essence",
    "/random": "Random mode - AI picks a word",
    "/browse": "Browse history",
    "/stats": "Show learning statistics",
    "/service": "Switch API service",
    "/test": "Test API connection",
    "/clear": "Clear the screen",
    "/exit": "Exit the program",
}

# prompt_toolkit style
PT_STYLE = PTStyle.from_dict({
    'completion-menu.completion': 'bg:#333333 #ffffff',
    'completion-menu.completion.current': 'bg:#00aaaa #000000',
    'completion-menu.meta.completion': 'bg:#333333 #888888',
    'completion-menu.meta.completion.current': 'bg:#00aaaa #000000',
})


class SlashCommandCompleter(Completer):
    """Completer for slash commands with descriptions."""

    def __init__(self, commands: dict):
        self.commands = commands

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor

        # Only complete if starts with /
        if text.startswith("/"):
            for cmd, desc in self.commands.items():
                if cmd.startswith(text.lower()):
                    # Show command with description
                    yield Completion(
                        cmd,
                        start_position=-len(text),
                        display=cmd,
                        display_meta=desc
                    )
        elif text == "":
            # Show hint when empty
            pass


def prompt_with_slash_commands(prompt_text: str, commands: dict) -> str:
    """
    Custom prompt with real-time slash command completion.
    """
    completer = SlashCommandCompleter(commands)

    try:
        result = pt_prompt(
            f"{prompt_text} ",
            completer=completer,
            style=PT_STYLE,
            complete_while_typing=True,
        )
        return result.strip()
    except (EOFError, KeyboardInterrupt):
        return "/exit"

def get_speaker_display_name(role: str) -> str:
    """Convert speaker tag to display name."""
    return SPEAKER_NAMES.get(role.lower(), role)

def format_dialogue(text: str, use_names: bool = True) -> Text:
    """
    Parses dialogue text and applies colors to speakers.
    Optionally converts speaker tags to readable names.
    """
    formatted_text = Text()
    lines = text.splitlines()

    speaker_pattern = re.compile(r"^\[(speaker\d+|asker)\]", re.IGNORECASE)

    for line in lines:
        match = speaker_pattern.match(line)
        if match:
            role = match.group(1).lower()
            color = SPEAKER_COLORS.get(role, "white")
            style = "bold" if role == "speaker4" else ""

            if use_names:
                display_name = get_speaker_display_name(role)
                # Replace [speakerX] with [DisplayName]
                new_line = re.sub(r"^\[(speaker\d+|asker)\]", f"[{display_name}]", line, flags=re.IGNORECASE)
            else:
                new_line = line

            full_style = f"{style} {color}".strip()
            formatted_text.append(new_line + "\n", style=full_style)
        else:
            formatted_text.append(line + "\n")

    return formatted_text

# Database wrapper functions (for backward compatibility with existing code)
def save_dialogue_to_file(target_word: str, history: list[dict], mode: str = "learn"):
    """Save dialogue to database."""
    db.save_dialogue(target_word, history, mode)

def load_history(target_word: str, mode: str = "learn") -> list[dict]:
    """Load dialogue from database."""
    return db.load_dialogue(target_word, mode)

def get_learning_stats() -> dict:
    """Get learning statistics from database."""
    return db.get_stats()

def format_time_ago(dt: datetime.datetime) -> str:
    """Format datetime as relative time string."""
    if not dt:
        return ""

    now = datetime.datetime.now()
    diff = now - dt

    if diff.days > 0:
        return f"{diff.days} day{'s' if diff.days > 1 else ''} ago"
    elif diff.seconds >= 3600:
        hours = diff.seconds // 3600
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    elif diff.seconds >= 60:
        minutes = diff.seconds // 60
        return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
    else:
        return "just now"

def delete_history(target_word: str, mode: str = "learn") -> bool:
    """Delete dialogue from database."""
    return db.delete_dialogue(target_word, mode)

def search_history(query: str, mode: str = "learn") -> list[tuple[str, datetime.datetime]]:
    """Search words in database."""
    results = db.search_words(query, mode)
    return [(r['word'], r['updated_at'] if isinstance(r['updated_at'], datetime.datetime)
             else datetime.datetime.fromisoformat(r['updated_at']) if r['updated_at'] else datetime.datetime.now())
            for r in results]

def get_all_history_sorted(mode: str = "learn") -> list[tuple[str, datetime.datetime]]:
    """Get all words sorted by time from database."""
    results = db.get_all_words(mode)
    return [(r['word'], r['updated_at'] if isinstance(r['updated_at'], datetime.datetime)
             else datetime.datetime.fromisoformat(r['updated_at']) if r['updated_at'] else datetime.datetime.now())
            for r in results]

def clear_screen():
    """Clear terminal screen."""
    os.system('cls' if os.name == 'nt' else 'clear')

def interactive_loop(ai_client: AIClient, messages: list[dict], target_word: str, prompt_manager: PromptManager):
    """
    Shared interactive loop for learning sessions.
    Returns new target word if user switches, None otherwise.
    """
    console.print(Panel(
        "[bold yellow]Interactive Mode[/bold yellow]\n"
        "You are now the [bold]Asker[/bold]. Ask follow-up questions about the word.\n"
        "[dim]Type '/' to see available commands.[/dim]",
        border_style="yellow"
    ))

    turn_count = 0

    while True:
        user_input = prompt_with_slash_commands(">", SLASH_COMMANDS)

        # Handle slash commands
        if user_input == "/exit":
            break

        if user_input == "/help":
            console.print("\n[bold]Available Commands:[/bold]")
            for cmd, desc in SLASH_COMMANDS.items():
                console.print(f"  [cyan]{cmd}[/cyan] - {desc}")
            console.print()
            continue

        if user_input == "/history":
            console.print(Panel(
                format_dialogue("\n".join([m['content'] for m in messages if m['role'] == 'assistant'])),
                title=f"Full Dialogue: {target_word}",
                border_style="green"
            ))
            continue

        if user_input == "/save":
            save_dialogue_to_file(target_word, messages)
            console.print("[green]Dialogue saved![/green]")
            continue

        if user_input == "/clear":
            clear_screen()
            continue

        if user_input == "/new":
            new_word = Prompt.ask("[bold green]Enter new word[/bold green]")
            if new_word.strip():
                return new_word.strip()
            continue

        if not user_input.strip():
            continue

        messages.append({"role": "user", "content": f"[Asker]: {user_input}"})

        try:
            console.print()  # New line before response
            full_response = ""

            def on_chunk(text: str):
                nonlocal full_response
                full_response += text
                console.print(text, end="", highlight=False)

            ai_client.chat_stream(messages, on_chunk)
            console.print()  # New line after response

            messages.append({"role": "assistant", "content": full_response})
            save_dialogue_to_file(target_word, messages)

            turn_count += 1
            if turn_count % 5 == 0:
                console.print("[dim]Tip: Type '/' to see available commands[/dim]")

        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            # Remove the failed user message
            messages.pop()

    return None


def start_simple_learn(config_loader: ConfigLoader, prompt_manager: PromptManager, initial_word: str = None):
    """
    Simple learn mode - provides deep explanation of word essence.
    No dialogue, just a focused explanation of the word's core feeling.
    """
    target_word = initial_word

    if not target_word:
        target_word = Prompt.ask("[bold green]Enter the word you want to understand[/bold green]").strip()

    if not target_word:
        console.print("[yellow]No word entered.[/yellow]")
        return

    service_config = config_loader.get_service_config()
    ai_client = AIClient(service_config)

    system_prompt = prompt_manager.get_simple_learn_system()
    user_prompt = prompt_manager.get_simple_learn_prompt(target_word)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    console.print(f"\n[cyan]Exploring the essence of:[/cyan] [bold]{target_word}[/bold]\n")
    console.print(Panel(f"[dim]母语者眼中，\"{target_word}\" 真正的感觉[/dim]", border_style="cyan"))
    console.print()

    try:
        full_response = ""

        def on_chunk(text: str):
            nonlocal full_response
            full_response += text
            console.print(text, end="", highlight=False)

        ai_client.chat_stream(messages, on_chunk)
        console.print("\n")

        # Save to history
        messages.append({"role": "assistant", "content": full_response})
        save_simple_learn_to_file(target_word, messages)

        # Allow follow-up questions
        console.print(Panel(
            "[bold yellow]Follow-up Mode[/bold yellow]\n"
            "Ask more questions about this word, or type '/exit' to return.",
            border_style="yellow"
        ))

        while True:
            user_input = prompt_with_slash_commands(">", {
                "/exit": "Return to main menu",
                "/clear": "Clear the screen",
            })

            if user_input == "/exit":
                break

            if user_input == "/clear":
                clear_screen()
                continue

            if not user_input.strip():
                continue

            messages.append({"role": "user", "content": user_input})

            try:
                console.print()
                full_response = ""

                def on_chunk(text: str):
                    nonlocal full_response
                    full_response += text
                    console.print(text, end="", highlight=False)

                ai_client.chat_stream(messages, on_chunk)
                console.print("\n")

                messages.append({"role": "assistant", "content": full_response})

            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                messages.pop()

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")


def save_simple_learn_to_file(target_word: str, messages: list[dict]):
    """Save simple learn content using the standard save function with simple mode."""
    save_dialogue_to_file(target_word, messages, mode="simple")


def start_learning_session(config_loader: ConfigLoader, prompt_manager: PromptManager, initial_word: str = None):
    """Start a learning session, optionally with a pre-specified word."""

    target_word = initial_word

    while True:  # Loop to support !new command
        if not target_word:
            target_word = Prompt.ask("[bold green]Enter the word you want to learn[/bold green]").strip()

        if not target_word:
            console.print("[yellow]No word entered.[/yellow]")
            return

        file_path = get_history_file_path(target_word)
        messages = []

        service_config = config_loader.get_service_config()
        ai_client = AIClient(service_config)

        initial_system_prompt = prompt_manager.get_system_role_setup(target_word)
        setup_prompt_content = prompt_manager.get_initial_dialogue_request(target_word)

        if os.path.exists(file_path):
            console.print(f"\n[bold yellow]History found for '{target_word}'![/bold yellow]")
            console.print("1. View History")
            console.print("2. Continue Learning")
            console.print("3. Start Over")
            console.print("4. Delete History")

            action = IntPrompt.ask("Choose action", choices=["1", "2", "3", "4"], default=2)

            if action == 1:
                loaded_messages = load_history(target_word)
                if loaded_messages:
                    full_text = Text()
                    for msg in loaded_messages:
                        full_text.append(format_dialogue(msg['content']))
                        full_text.append("\n")
                    console.print(Panel(full_text, title=f"History: {target_word}", border_style="green"))
                else:
                    console.print("[yellow]History file is empty or invalid.[/yellow]")
                return

            elif action == 2:
                try:
                    loaded_messages = load_history(target_word)
                    if loaded_messages:
                        messages = [
                            {"role": "system", "content": initial_system_prompt},
                            {"role": "user", "content": setup_prompt_content}
                        ] + loaded_messages

                        console.print(f"[green]Loaded {len(loaded_messages)} previous turns.[/green]")
                        last_msg = messages[-1]['content']
                        console.print(Panel(format_dialogue(last_msg), title="Last Context", border_style="dim"))
                    else:
                        console.print("[yellow]Could not parse history, starting fresh.[/yellow]")
                except Exception as e:
                    console.print(f"[red]Error loading history: {e}. Starting fresh.[/red]")

            elif action == 3:
                console.print("[yellow]Starting fresh session...[/yellow]")

            elif action == 4:
                if Confirm.ask(f"[red]Delete history for '{target_word}'?[/red]"):
                    if delete_history(target_word):
                        console.print(f"[green]Deleted history for '{target_word}'.[/green]")
                    else:
                        console.print("[yellow]History file not found.[/yellow]")
                return

        # Fresh Start Logic
        if not messages:
            messages = [
                {"role": "system", "content": initial_system_prompt},
                {"role": "user", "content": setup_prompt_content}
            ]
            console.print(f"\n[cyan]Generating dialogue for:[/cyan] [bold]{target_word}[/bold]\n")

            try:
                full_response = ""

                def on_chunk(text: str):
                    nonlocal full_response
                    full_response += text
                    console.print(text, end="", highlight=False)

                ai_client.chat_stream(messages, on_chunk)
                console.print("\n")

                messages.append({"role": "assistant", "content": full_response})
                save_dialogue_to_file(target_word, messages)

            except Exception as e:
                console.print(f"[bold red]Error:[/bold red] {e}")
                return

        # Interactive loop - may return a new word to switch to
        new_word = interactive_loop(ai_client, messages, target_word, prompt_manager)

        if new_word:
            target_word = new_word
            continue
        else:
            break


def start_random_session(config_loader: ConfigLoader, prompt_manager: PromptManager):
    service_config = config_loader.get_service_config()
    ai_client = AIClient(service_config)

    console.print(Panel("[bold cyan]Random Mode[/bold cyan]\nSelecting a word for you...", border_style="cyan"))

    try:
        random_prompt = prompt_manager.construct_random_word_prompt()
        temp_messages = [{"role": "user", "content": random_prompt}]

        console.print()
        full_response = ""

        def on_chunk(text: str):
            nonlocal full_response
            full_response += text
            console.print(text, end="", highlight=False)

        ai_client.chat_stream(temp_messages, on_chunk)
        console.print("\n")

        response_text = full_response

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        return

    # Parse response to find TARGET_WORD
    lines = response_text.splitlines()
    target_word = None
    dialogue_lines = []

    for line in lines:
        if line.strip().upper().startswith("TARGET_WORD:"):
            target_word = line.split(":", 1)[1].strip()
        else:
            dialogue_lines.append(line)

    if not target_word:
        console.print("[yellow]Could not detect target word. Using fallback.[/yellow]")
        target_word = "Unknown_Random_Word"
        dialogue_text = response_text
    else:
        dialogue_text = "\n".join(dialogue_lines).strip()

    console.print(f"[bold green]Word:[/bold green] [bold underline]{target_word}[/bold underline]\n")

    initial_system_prompt = prompt_manager.get_system_role_setup(target_word)

    messages = [
        {"role": "system", "content": initial_system_prompt},
        {"role": "user", "content": f"Generate an educational dialogue for the word '{target_word}'."},
        {"role": "assistant", "content": dialogue_text}
    ]

    save_dialogue_to_file(target_word, messages)

    # Interactive loop
    new_word = interactive_loop(ai_client, messages, target_word, prompt_manager)

    if new_word:
        # If user wants to switch to a new word, start a new session
        start_learning_session(ConfigLoader(), prompt_manager, new_word)


def show_history_browser():
    """Browse and search history."""
    history_dir = get_history_dir()

    if not os.path.exists(history_dir):
        console.print("[yellow]No history found. Start learning first![/yellow]")
        return

    while True:
        console.print(Panel("[bold cyan]History Browser[/bold cyan]", border_style="cyan"))
        console.print("1. Browse All (by date)")
        console.print("2. Search")
        console.print("3. Random Review (5 words)")
        console.print("4. Back to Menu")

        choice = IntPrompt.ask("Choose", choices=["1", "2", "3", "4"], default=1)

        if choice == 1:
            # Browse all
            all_history = get_all_history_sorted()
            if not all_history:
                console.print("[yellow]No history files found.[/yellow]")
                continue

            # Paginate
            page_size = 10
            page = 0
            total_pages = (len(all_history) + page_size - 1) // page_size

            while True:
                start = page * page_size
                end = min(start + page_size, len(all_history))
                page_items = all_history[start:end]

                table = Table(title=f"History ({page + 1}/{total_pages})")
                table.add_column("#", style="dim", width=4)
                table.add_column("Word", style="green")
                table.add_column("Last Updated", style="dim")

                for idx, (word, mtime) in enumerate(page_items, start + 1):
                    table.add_row(str(idx), word, format_time_ago(mtime))

                console.print(table)
                console.print("[dim]Enter number to select, 'n' next, 'p' prev, 'q' quit[/dim]")

                nav = Prompt.ask("").strip().lower()

                if nav == 'q':
                    break
                elif nav == 'n' and page < total_pages - 1:
                    page += 1
                elif nav == 'p' and page > 0:
                    page -= 1
                elif nav.isdigit():
                    idx = int(nav) - 1
                    if 0 <= idx < len(all_history):
                        selected_word = all_history[idx][0]
                        console.print(f"\n[green]Selected: {selected_word}[/green]")
                        # Show options
                        console.print("1. View")
                        console.print("2. Continue Learning")
                        console.print("3. Delete")
                        console.print("4. Cancel")

                        action = IntPrompt.ask("Action", choices=["1", "2", "3", "4"], default=1)

                        if action == 1:
                            loaded = load_history(selected_word)
                            if loaded:
                                full_text = Text()
                                for msg in loaded:
                                    full_text.append(format_dialogue(msg['content']))
                                    full_text.append("\n")
                                console.print(Panel(full_text, title=f"History: {selected_word}", border_style="green"))
                        elif action == 2:
                            return selected_word  # Return word to learn
                        elif action == 3:
                            if Confirm.ask(f"[red]Delete '{selected_word}'?[/red]"):
                                delete_history(selected_word)
                                console.print("[green]Deleted.[/green]")
                                all_history = get_all_history_sorted()  # Refresh
                                total_pages = (len(all_history) + page_size - 1) // page_size
                                if page >= total_pages:
                                    page = max(0, total_pages - 1)

        elif choice == 2:
            # Search
            query = Prompt.ask("[bold]Search word[/bold]").strip()
            if not query:
                continue

            results = search_history(query)
            if not results:
                console.print(f"[yellow]No results for '{query}'[/yellow]")
                continue

            table = Table(title=f"Search Results: '{query}'")
            table.add_column("#", style="dim", width=4)
            table.add_column("Word", style="green")
            table.add_column("Last Updated", style="dim")

            for idx, (word, mtime) in enumerate(results[:20], 1):
                table.add_row(str(idx), word, format_time_ago(mtime))

            console.print(table)

            if results:
                sel = Prompt.ask("[dim]Enter number to select, or press Enter to continue[/dim]").strip()
                if sel.isdigit():
                    idx = int(sel) - 1
                    if 0 <= idx < len(results):
                        return results[idx][0]  # Return word to learn

        elif choice == 3:
            # Random review
            all_files = [f for f in os.listdir(history_dir) if f.endswith(".txt")]

            if not all_files:
                console.print("[yellow]No history files found.[/yellow]")
                continue

            sample_size = min(len(all_files), 5)
            random_files = random.sample(all_files, sample_size)
            words = [f.replace(".txt", "") for f in random_files]

            console.print(Panel(f"[bold cyan]Random Review[/bold cyan]\n{sample_size} words from your studies:", border_style="cyan"))

            for idx, word in enumerate(words, 1):
                console.print(f"{idx}. [bold green]{word}[/bold green]")

            sel = Prompt.ask("\n[dim]Enter number to review, or press Enter to continue[/dim]").strip()
            if sel.isdigit():
                idx = int(sel) - 1
                if 0 <= idx < len(words):
                    return words[idx]  # Return word to learn

        elif choice == 4:
            return None


def show_stats():
    """Show learning statistics."""
    stats = get_learning_stats()

    table = Table(title="Learning Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Words Learned", str(stats["total_words"]))

    if stats["last_word"]:
        table.add_row("Last Word", stats["last_word"])
        table.add_row("Last Study Time", format_time_ago(stats["last_time"]))

    console.print(table)
    Prompt.ask("\n[dim]Press Enter to continue[/dim]")


def main_menu(config_loader: ConfigLoader, prompt_manager: PromptManager):
    while True:
        try:
            active_service = config_loader.get_active_service_name()
        except:
            active_service = "Unknown"

        # Get stats for header
        stats = get_learning_stats()
        stats_line = f"Words: [bold]{stats['total_words']}[/bold]"
        if stats["last_word"]:
            stats_line += f" | Last: [bold]{stats['last_word']}[/bold] ({format_time_ago(stats['last_time'])})"

        console.print(Panel(
            f"[bold blue]English Dailize CLI[/bold blue]\n"
            f"Service: [bold green]{active_service}[/bold green] | {stats_line}\n"
            f"[dim]Type '/' to see available commands[/dim]",
            border_style="blue"
        ))

        user_input = prompt_with_slash_commands(">", MENU_COMMANDS)

        if user_input == "/learn":
            start_learning_session(config_loader, prompt_manager)

        elif user_input == "/simple":
            start_simple_learn(config_loader, prompt_manager)

        elif user_input == "/random":
            start_random_session(config_loader, prompt_manager)

        elif user_input == "/browse":
            word_to_learn = show_history_browser()
            if word_to_learn:
                start_learning_session(config_loader, prompt_manager, word_to_learn)

        elif user_input == "/stats":
            show_stats()

        elif user_input == "/service":
            services = config_loader.get_available_services()
            console.print("\n[bold]Available Services:[/bold]")
            for idx, s in enumerate(services, 1):
                marker = " [green](active)[/green]" if s == active_service else ""
                console.print(f"{idx}. {s}{marker}")
            s_choice = IntPrompt.ask("Select service", choices=[str(i) for i in range(1, len(services)+1)])
            try:
                config_loader.set_active_service(services[s_choice - 1])
                console.print(f"[green]Switched to {services[s_choice - 1]}[/green]")
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")

        elif user_input == "/test":
            service_config = config_loader.get_service_config()
            ai_client = AIClient(service_config)
            console.print(f"\n[cyan]Testing connection...[/cyan]")
            if ai_client.test_connection():
                console.print(f"[bold green]Connection Successful![/bold green]")
            else:
                console.print(f"[bold red]Connection Failed![/bold red]")

        elif user_input == "/clear":
            clear_screen()
            continue

        elif user_input == "/exit":
            console.print("[yellow]Goodbye![/yellow]")
            sys.exit(0)

        elif user_input and not user_input.startswith("/"):
            # Treat non-command input as a word to learn
            start_learning_session(config_loader, prompt_manager, user_input)

        console.print("\n")


def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="English Dailize CLI - Learn English vocabulary through AI dialogues")
    parser.add_argument("word", nargs="?", help="Word to learn directly")
    parser.add_argument("--random", "-r", action="store_true", help="Start random mode directly")
    parser.add_argument("--simple", "-S", action="store_true", help="Simple learn mode - deep explanation of word essence")
    parser.add_argument("--stats", "-s", action="store_true", help="Show statistics and exit")

    args = parser.parse_args()

    try:
        config_loader = ConfigLoader()
        prompt_manager = PromptManager()
    except Exception as e:
        console.print(f"[bold red]Initialization Error:[/bold red] {e}")
        sys.exit(1)

    # Handle direct commands
    if args.stats:
        show_stats()
        return

    if args.random:
        start_random_session(config_loader, prompt_manager)
        return

    if args.simple:
        start_simple_learn(config_loader, prompt_manager, args.word)
        return

    if args.word:
        start_learning_session(config_loader, prompt_manager, args.word)
        return

    # Default: show menu
    main_menu(config_loader, prompt_manager)

if __name__ == "__main__":
    main()
