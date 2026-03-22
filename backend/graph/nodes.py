import json
import httpx
from graph.state import AgentState
from graph.context import emit
from tools.ast_parser import get_ast_summary

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.1:latest"
MAX_RETRIES = 2


# ─────────────────────────────────────────────
# Ollama streaming helper
# ─────────────────────────────────────────────

async def _llm_stream(prompt: str, agent_name: str) -> str:
    """
    Stream tokens from Ollama, forwarding each token to the WebSocket queue
    so the frontend can display reasoning in real time.
    Returns the complete response text.
    """
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": True,
        "options": {"temperature": 0.2, "num_predict": 2048},
    }
    full_text = ""

    async with httpx.AsyncClient(timeout=180.0) as client:
        async with client.stream("POST", OLLAMA_URL, json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    token = data.get("response", "")
                    if token:
                        full_text += token
                        await emit({"type": "token", "agent": agent_name, "token": token})
                    if data.get("done"):
                        break
                except json.JSONDecodeError:
                    continue

    return full_text


def _parse_json(raw: str) -> dict:
    """Safely extract JSON from LLM output, stripping markdown fences."""
    raw = raw.strip()
    if "```" in raw:
        parts = raw.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            try:
                return json.loads(part)
            except json.JSONDecodeError:
                continue
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


# ─────────────────────────────────────────────
# Node 1: Planner
# ─────────────────────────────────────────────

async def planner_node(state: AgentState) -> dict:
    await emit({"type": "agent_start", "agent": "planner", "label": "Planner"})

    prompt = f"""You are a senior software engineer planning a debugging session.

Given the following {state['language']} code, create a focused debugging plan.
Identify what categories of issues to look for and in what order.

Respond with a JSON object:
{{
  "plan": [
    "Check for ...",
    "Look for ...",
    "Verify ..."
  ]
}}

Only JSON. No markdown. No explanation.

Code:
```{state['language']}
{state['code']}
```"""

    raw = await _llm_stream(prompt, "planner")
    parsed = _parse_json(raw)
    plan = parsed.get("plan", ["Analyze for syntax errors", "Check runtime errors", "Review logic"])

    await emit({"type": "agent_done", "agent": "planner", "summary": f"Created {len(plan)}-step plan"})
    return {"plan": plan}


# ─────────────────────────────────────────────
# Node 2: Analyzer
# ─────────────────────────────────────────────

async def analyzer_node(state: AgentState) -> dict:
    await emit({"type": "agent_start", "agent": "analyzer", "label": "Analyzer"})

    # Fast AST pre-scan (no LLM needed, runs instantly)
    ast_summary = get_ast_summary(state["code"], state["language"])
    await emit({"type": "log", "agent": "analyzer", "content": f"AST scan: {ast_summary}"})

    plan_text = "\n".join(f"- {p}" for p in state.get("plan", []))

    prompt = f"""You are an expert code debugger. Analyze the code below thoroughly.

Debugging plan to follow:
{plan_text}

Static analysis notes: {ast_summary}

Return ONLY a JSON object with this exact structure:
{{
  "bugs": [
    {{
      "line": <integer or null>,
      "type": "<SyntaxError|LogicError|RuntimeError|NameError|TypeError|StyleIssue>",
      "description": "<clear description of the problem>",
      "severity": "<high|medium|low>"
    }}
  ],
  "explanation": "<plain English summary of all issues for a beginner>"
}}

Language: {state['language']}

Code:
```{state['language']}
{state['code']}
```"""

    raw = await _llm_stream(prompt, "analyzer")
    parsed = _parse_json(raw)

    bugs = parsed.get("bugs", [])
    explanation = parsed.get("explanation", "Analysis complete.")

    await emit({"type": "agent_done", "agent": "analyzer", "summary": f"Found {len(bugs)} issue(s)"})
    return {"ast_summary": ast_summary, "bugs": bugs, "explanation": explanation}


# ─────────────────────────────────────────────
# Node 3: Fixer
# ─────────────────────────────────────────────

async def fixer_node(state: AgentState) -> dict:
    retry = state.get("retry_count", 0)
    label = "Fixer" if retry == 0 else f"Fixer (retry {retry})"
    await emit({"type": "agent_start", "agent": "fixer", "label": label})

    bugs_text = json.dumps(state.get("bugs", []), indent=2)
    verifier_feedback = state.get("verification_notes", "")
    feedback_section = f"\nVerifier feedback from last attempt:\n{verifier_feedback}" if verifier_feedback else ""

    prompt = f"""You are an expert {state['language']} developer. Fix ALL bugs listed below.

Bugs to fix:
{bugs_text}
{feedback_section}

Rules:
- Return the COMPLETE fixed code, not just the changed lines
- Do not add unnecessary changes
- Preserve the original logic and structure where correct
- Add a short inline comment on each changed line starting with # FIX:

Return ONLY a JSON object:
{{
  "fixed_code": "<complete corrected code as a string>"
}}

Original code:
```{state['language']}
{state['code']}
```"""

    raw = await _llm_stream(prompt, "fixer")
    parsed = _parse_json(raw)
    fixed_code = parsed.get("fixed_code", state["code"])

    await emit({"type": "agent_done", "agent": "fixer", "summary": "Patch generated"})
    return {"fixed_code": fixed_code}


# ─────────────────────────────────────────────
# Node 4: Verifier
# ─────────────────────────────────────────────

async def verifier_node(state: AgentState) -> dict:
    await emit({"type": "agent_start", "agent": "verifier", "label": "Verifier"})

    bugs_text = json.dumps(state.get("bugs", []), indent=2)

    prompt = f"""You are a code reviewer verifying that a bug fix is correct.

Original bugs reported:
{bugs_text}

Fixed code to review:
```{state['language']}
{state.get('fixed_code', '')}
```

Check:
1. Does the fixed code actually address every reported bug?
2. Does it introduce any new bugs?
3. Is the logic still correct?

Return ONLY a JSON object:
{{
  "passed": <true|false>,
  "notes": "<what is still wrong, or 'All issues resolved' if passed>"
}}"""

    raw = await _llm_stream(prompt, "verifier")
    parsed = _parse_json(raw)

    passed = parsed.get("passed", True)
    notes = parsed.get("notes", "Verification complete.")

    retry_count = state.get("retry_count", 0)

    if passed:
        await emit({"type": "agent_done", "agent": "verifier", "summary": "Fix verified ✓"})
        await emit({"type": "result", "bugs": state.get("bugs", []), "explanation": state.get("explanation", ""),
                    "fixed_code": state.get("fixed_code", ""), "verification_passed": True})
    else:
        await emit({"type": "agent_done", "agent": "verifier",
                    "summary": f"Fix incomplete — retry {retry_count + 1}/{MAX_RETRIES}"})

    return {
        "verification_passed": passed,
        "verification_notes": notes,
        "retry_count": retry_count + 1,
    }


# ─────────────────────────────────────────────
# Conditional edge: retry or finish
# ─────────────────────────────────────────────

def should_retry(state: AgentState) -> str:
    if not state.get("verification_passed", True) and state.get("retry_count", 0) <= MAX_RETRIES:
        return "retry"
    # Emit final result if we exhausted retries without passing
    return "done"