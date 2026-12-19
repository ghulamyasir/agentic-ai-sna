import json
import os
import re
from typing import Any, Dict, Tuple

import httpx

from app.tools import check_server_status, run_math_tool, save_note_to_db

ROUTER_SYSTEM_PROMPT = (
    "You are an Agentic AI assistant deployed on a cloud Linux server. "
    "Choose exactly ONE tool to fulfill the user's request and respond ONLY with a JSON object:\n"
    '{"tool": "server_status" | "save_note" | "math_tool" | "none", "argument": "<string>"}\n'
    "Rules:\n"
    '- Use "server_status" for CPU, RAM, disk, uptime, or server health questions.\n'
    '- Use "save_note" when the user wants to save, remember, store, or log a note in PostgreSQL. Put the note text in "argument".\n'
    '- Use "math_tool" for calculations/arithmetic. Put ONLY the math expression (e.g. "125 * 4 + 18") in "argument".\n'
    '- Use "none" for general questions.'
)


def _call_groq(system_prompt: str, user_prompt: str) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
    if not api_key or api_key.startswith("PASTE_"):
        raise RuntimeError("GROQ_API_KEY is not configured in /opt/agentic-ai/.env")

    with httpx.Client(timeout=25.0) as client:
        resp = client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.2,
                "max_tokens": 350,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()


def _call_gemini(system_prompt: str, user_prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    if not api_key or api_key.startswith("PASTE_"):
        raise RuntimeError("GEMINI_API_KEY is not configured in /opt/agentic-ai/.env")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    with httpx.Client(timeout=25.0) as client:
        resp = client.post(
            url,
            headers={"Content-Type": "application/json"},
            json={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 350},
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def _call_llm(system_prompt: str, user_prompt: str) -> str:
    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    if provider == "gemini":
        return _call_gemini(system_prompt, user_prompt)
    return _call_groq(system_prompt, user_prompt)


def _fallback_route(user_prompt: str) -> Tuple[str, str]:
    text = user_prompt.lower()
    if any(k in text for k in ("status", "cpu", "ram", "memory", "disk", "health", "server")):
        return "server_status", ""
    if any(k in text for k in ("save note", "store note", "remember", "log note", "note:")):
        cleaned = re.sub(r"^(please\s+)?(save|store|log)\s+(a\s+)?note(\s+to\s+db)?\s*:?\s*", "", user_prompt, flags=re.I)
        return "save_note", cleaned.strip() or user_prompt
    math_match = re.search(r"([0-9][0-9\.\s\+\-\*\/\(\)%^]+)", user_prompt)
    if math_match and any(op in math_match.group(1) for op in ("+", "-", "*", "/", "%")):
        return "math_tool", math_match.group(1).replace("^", "**").strip()
    return "none", ""


def _parse_route(raw: str, user_prompt: str) -> Tuple[str, str]:
    match = re.search(r"\{.*?\}", raw, re.S)
    if match:
        try:
            parsed = json.loads(match.group(0))
            tool = str(parsed.get("tool", "none")).strip()
            arg = str(parsed.get("argument", "")).strip()
            if tool in ("server_status", "save_note", "math_tool", "none"):
                return tool, arg
        except json.JSONDecodeError:
            pass
    return _fallback_route(user_prompt)


def run_agent(user_prompt: str) -> Dict[str, Any]:
    """Select a tool via LLM (with deterministic fallback), execute it, and summarize."""
    llm_error = None
    try:
        raw_route = _call_llm(ROUTER_SYSTEM_PROMPT, user_prompt)
        tool_name, tool_arg = _parse_route(raw_route, user_prompt)
    except Exception as exc:
        llm_error = str(exc)
        tool_name, tool_arg = _fallback_route(user_prompt)

    if tool_name == "server_status":
        tool_result = check_server_status()
    elif tool_name == "save_note":
        note_text = tool_arg or user_prompt
        tool_result = save_note_to_db(note_text)
    elif tool_name == "math_tool":
        expr = tool_arg or user_prompt
        tool_result = run_math_tool(expr)
    else:
        tool_result = {"message": "No external tool required."}

    # Generate concise natural-language summary
    try:
        summary_prompt = (
            f"User request: {user_prompt}\n"
            f"Tool used: {tool_name}\n"
            f"Tool output JSON: {json.dumps(tool_result)}\n\n"
            "Write a clear, concise 1-3 sentence response explaining the result to the user."
        )
        ai_response = _call_llm(
            "You are a concise cloud operations Agentic AI assistant.",
            summary_prompt,
        )
    except Exception as exc:
        if llm_error is None:
            llm_error = str(exc)
        if tool_name == "server_status":
            ai_response = (
                f"Server {tool_result['hostname']} is healthy with {tool_result['cpu_count']} vCPUs, "
                f"{tool_result['memory_mb']['available']} MB RAM available, and "
                f"{tool_result['disk_gb']['free']} GB free disk space."
            )
        elif tool_name == "save_note":
            saved = tool_result["saved_note"]
            ai_response = f"Saved note #{saved['id']} to PostgreSQL: \"{saved['content']}\"."
        elif tool_name == "math_tool" and tool_result.get("valid"):
            ai_response = f"Computed {tool_result['expression']} = {tool_result['result']}."
        else:
            ai_response = f"Request processed using tool '{tool_name}'. Configure your API key in .env for full LLM responses."

    return {
        "tool_used": tool_name,
        "tool_result": tool_result,
        "ai_response": ai_response,
        "llm_provider": os.getenv("LLM_PROVIDER", "groq"),
        "llm_warning": llm_error,
    }
