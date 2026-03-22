import httpx
import json
from tools.ast_parser import get_ast_summary

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.1"


SYSTEM_PROMPT = """You are an expert code debugger. Analyze the given code and respond ONLY with a valid JSON object — no markdown, no preamble.

The JSON must follow this exact structure:
{
  "bugs": [
    {
      "line": <line number or null>,
      "type": "<SyntaxError | LogicError | RuntimeError | StyleIssue>",
      "description": "<what is wrong>",
      "severity": "<high | medium | low>"
    }
  ],
  "explanation": "<plain English summary of all issues found>",
  "fixed_code": "<the complete corrected code as a string>"
}

If no bugs are found, return an empty bugs array and say so in the explanation."""


async def call_ollama(prompt: str) -> str:
    """Send a prompt to local Ollama and return the response text."""
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,   # Low temp = more deterministic fixes
            "num_predict": 2048,
        }
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(OLLAMA_URL, json=payload)
        response.raise_for_status()
        data = response.json()
        return data.get("response", "")


def parse_llm_response(raw: str) -> dict:
    """Extract and parse the JSON block from LLM output."""
    # Strip markdown code fences if present
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: return a structured error if LLM response wasn't clean JSON
        return {
            "bugs": [],
            "explanation": "Could not parse LLM response. Raw output: " + raw[:300],
            "fixed_code": ""
        }


async def analyze_code(code: str, language: str) -> dict:
    """
    Main entry point: runs static AST analysis + LLM analysis,
    merges results, and returns a DebugResponse-shaped dict.
    """
    agent_log = []

    # Step 1: Static AST analysis (fast, no LLM needed)
    agent_log.append("🔍 [Analyzer] Running AST static analysis...")
    ast_summary = get_ast_summary(code, language)
    agent_log.append(f"📋 [AST] {ast_summary}")

    # Step 2: Build prompt for LLM
    agent_log.append("🤖 [LLM] Sending code to Ollama (llama3.1)...")
    prompt = f"""{SYSTEM_PROMPT}

Language: {language}
AST Notes: {ast_summary}

Code to debug:
```{language}
{code}
```
"""

    # Step 3: Call Ollama
    raw_response = await call_ollama(prompt)
    agent_log.append("✅ [LLM] Response received.")

    # Step 4: Parse response
    parsed = parse_llm_response(raw_response)
    agent_log.append(f"🐛 [Result] Found {len(parsed.get('bugs', []))} issue(s).")

    return {
        "bugs": parsed.get("bugs", []),
        "explanation": parsed.get("explanation", "No explanation provided."),
        "fixed_code": parsed.get("fixed_code", code),
        "agent_log": agent_log,
    }   