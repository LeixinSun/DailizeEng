import os
import sys
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from fastapi.responses import FileResponse, JSONResponse

# Add src to path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from config import ConfigLoader
from prompt_manager import PromptManager
from ai_client import AIClient
from . import database as db

app = FastAPI(title="English Dailize API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static directory setup
static_dir = os.path.join(os.path.dirname(current_dir), "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir)

app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Models
class ChatRequest(BaseModel):
    word: str

class MessageRequest(BaseModel):
    word: str
    message: str
    mode: str = "learn"

class ConfigResponse(BaseModel):
    active_service: str
    services: List[str]

class ConfigRequest(BaseModel):
    service: str

class HistoryResponse(BaseModel):
    files: List[str]

# Global instances (lazy loading or acting as singletons)
config_loader = ConfigLoader()
prompt_manager = PromptManager()

def get_ai_client():
    service_config = config_loader.get_service_config()
    return AIClient(service_config)

@app.get("/")
async def read_index():
    # Serve index.html from static
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "English Dailize API is running. index.html not found."}

@app.get("/api/config")
async def get_config():
    try:
        active = config_loader.get_active_service_name()
        services = config_loader.get_available_services()
        return {"active_service": active, "services": services}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/config")
async def set_config(request: ConfigRequest):
    try:
        config_loader.set_active_service(request.service)
        return {"success": True, "active_service": request.service}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class AddConfigRequest(BaseModel):
    name: str
    base_url: str
    api_key: str
    model: str

@app.post("/api/config/add")
async def add_config(request: AddConfigRequest):
    try:
        config = {
            "base_url": request.base_url,
            "api_key": request.api_key,
            "model": request.model
        }
        config_loader.add_service_config(request.name, config)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class DeleteConfigRequest(BaseModel):
    name: str

@app.post("/api/config/delete")
async def delete_config(request: DeleteConfigRequest):
    try:
        config_loader.delete_service_config(request.name)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/history")
async def get_history_list(mode: str = "all"):
    """Get history list. mode: 'learn', 'simple', or 'all'"""
    all_words = db.get_all_words(mode)

    # Return just words for backward compatibility, but include mode info
    files = [w["word"] for w in all_words]
    files_with_mode = [{"word": w["word"], "mode": w["mode"]} for w in all_words]

    return {"files": files, "files_with_mode": files_with_mode}

@app.get("/api/history/export")
async def export_history():
    """Export all words from both modes."""
    learn_words = db.get_all_words("learn")
    simple_words = db.get_all_words("simple")

    result = {
        "learn": sorted([w["word"] for w in learn_words]),
        "simple": sorted([w["word"] for w in simple_words])
    }
    return result

@app.get("/api/history/{word}")
async def get_word_history(word: str, mode: str = "learn"):
    """Get history for a word. Tries specified mode first, then the other."""
    messages = db.load_dialogue(word, mode)
    if not messages:
        # Try the other mode
        other_mode = "simple" if mode == "learn" else "learn"
        messages = db.load_dialogue(word, other_mode)
        if messages:
            mode = other_mode

    return {"word": word, "messages": messages, "mode": mode}

import re

# Helper function for filtering messages
def filter_messages_for_frontend(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    frontend_messages = []
    for msg in messages:
        role = msg['role']
        content = msg['content']
        
        # Always skip system prompts
        if role == 'system':
            continue
            
        # Skip setup prompts (heuristics based on known prompts)
        if role == 'user':
            # Check for standard dialogue setup
            if content.strip().startswith("Generate the initial dialogue"):
                continue
            # Check for random mode setup
            if content.strip().startswith("Generate an educational dialogue"):
                continue
            # Check for "Reference Style" which indicates the strict prompt
            if "Reference Style:" in content:
                continue

        frontend_messages.append(msg)
    return frontend_messages

# Helper to clean AI response (remove ** around speaker names)
def clean_ai_response(text: str) -> str:
    # Pattern: **[Speaker Name]** -> [Speaker Name]
    text = re.sub(r'\*\*(\[.*?\])\*\*', r'\1', text)
    # Pattern: **[Speaker Name] -> [Speaker Name] (sometimes missing closing **)
    text = re.sub(r'\*\*(\[.*?\])', r'\1', text)
    return text

@app.post("/api/chat/start")
async def start_chat(request: ChatRequest):
    word = request.word.strip()
    if not word:
        raise HTTPException(status_code=400, detail="Word is required")

    # Check if history exists (learn mode)
    messages = db.load_dialogue(word, mode="learn")
    if messages:
        return {"word": word, "messages": messages, "is_new": False, "mode": "learn"}

    # Start fresh
    client = get_ai_client()
    system_prompt = prompt_manager.get_system_role_setup(word)
    user_prompt = prompt_manager.get_initial_dialogue_request(word)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    try:
        response_text = client.chat(messages)
        response_text = clean_ai_response(response_text)

        messages.append({"role": "assistant", "content": response_text})
        db.save_dialogue(word, messages, mode="learn")

        frontend_messages = filter_messages_for_frontend(messages)

        return {"word": word, "messages": frontend_messages, "is_new": True, "mode": "learn"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/chat/message")
async def send_message(request: MessageRequest):
    word = request.word
    user_input = request.message
    mode = request.mode

    messages = db.load_dialogue(word, mode=mode)
    if not messages:
        raise HTTPException(status_code=404, detail="Session not found. Start chat first.")

    # Re-inject system prompt and setup prompt for context
    system_prompt = prompt_manager.get_system_role_setup(word)
    setup_prompt = prompt_manager.get_initial_dialogue_request(word)

    full_context = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": setup_prompt}
    ] + messages

    full_context.append({"role": "user", "content": f"[Asker]: {user_input}"})

    client = get_ai_client()
    try:
        response_text = client.chat(full_context)
        response_text = clean_ai_response(response_text)

        messages.append({"role": "user", "content": f"[Asker]: {user_input}"})
        messages.append({"role": "assistant", "content": response_text})

        db.save_dialogue(word, messages, mode=mode)

        return {"word": word, "messages": messages, "new_response": response_text, "mode": mode}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/random")
async def random_chat():
    client = get_ai_client()
    try:
        random_prompt = prompt_manager.construct_random_word_prompt()
        temp_messages = [{"role": "user", "content": random_prompt}]
        response_text = client.chat(temp_messages)
        response_text = clean_ai_response(response_text)

        # Parse response logic
        lines = response_text.splitlines()
        target_word = None
        dialogue_lines = []
        for line in lines:
            if line.strip().upper().startswith("TARGET_WORD:"):
                target_word = line.split(":", 1)[1].strip()
            else:
                dialogue_lines.append(line)

        if not target_word:
            target_word = "Unknown_Random"
            dialogue_text = response_text
        else:
            dialogue_text = "\n".join(dialogue_lines).strip()

        # Create history
        system_prompt = prompt_manager.get_system_role_setup(target_word)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Generate an educational dialogue for the word '{target_word}'."},
            {"role": "assistant", "content": dialogue_text}
        ]

        db.save_dialogue(target_word, messages, mode="learn")

        frontend_messages = filter_messages_for_frontend(messages)

        return {"word": target_word, "messages": frontend_messages, "mode": "learn"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/simple/start")
async def start_simple_learn(request: ChatRequest):
    """Simple learn mode - deep explanation of word essence."""
    word = request.word.strip()
    if not word:
        raise HTTPException(status_code=400, detail="Word is required")

    # Check if simple history exists
    messages = db.load_dialogue(word, mode="simple")
    if messages:
        return {"word": word, "messages": messages, "is_new": False, "mode": "simple"}

    client = get_ai_client()
    system_prompt = prompt_manager.get_simple_learn_system()
    user_prompt = prompt_manager.get_simple_learn_prompt(word)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]

    try:
        response_text = client.chat(messages)

        messages.append({"role": "assistant", "content": response_text})

        # Save to simple history only
        db.save_dialogue(word, messages, mode="simple")

        frontend_messages = filter_messages_for_frontend(messages)

        return {"word": word, "messages": frontend_messages, "is_new": True, "mode": "simple"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8991)
