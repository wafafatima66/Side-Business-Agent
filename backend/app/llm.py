"""One place for every model call: provider switch, model routing, prompt caching and cost tracking.

Providers (LLM_PROVIDER in .env):
  ollama      free, runs open models on your own laptop (https://ollama.com)
  openrouter  free ":free" models in the cloud, with daily limits (https://openrouter.ai)
  anthropic   Claude API (paid credits)
  bedrock     Claude on AWS Bedrock (paid)
"""
import json
import time
from dataclasses import asdict, dataclass

import httpx

from .config import settings

# USD per million tokens: (input, output, cache read). Free providers cost nothing.
CLAUDE_PRICES = {
    "smart": (2.00, 10.00, 0.10),  # Claude Sonnet 5.5
    "fast": (0.10, 0.50, 0.01),    # Claude Haiku 5.5 (prompts under 100K tokens)
}
CACHE_WRITE_MULTIPLIER = 1.25
OPENROUTER_RETRY_WAIT_S = 45


@dataclass
class LLMResult:
    text: str
    model: str
    tier: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float
    latency_s: float

    def to_dict(self) -> dict:
        return asdict(self)


def model_for(tier: str) -> str:
    p = settings.llm_provider
    smart = tier == "smart"
    if p == "ollama":
        return settings.ollama_model_smart if smart else settings.ollama_model_fast
    if p == "openrouter":
        return settings.openrouter_model_smart if smart else settings.openrouter_model_fast
    if p == "bedrock":
        return settings.bedrock_model_smart if smart else settings.bedrock_model_fast
    return settings.model_smart if smart else settings.model_fast


def complete(system: str, user: str, tier: str = "fast", max_tokens: int = 8000, json_mode: bool = False) -> LLMResult:
    start = time.time()
    provider = settings.llm_provider
    model = model_for(tier)
    if provider == "ollama":
        text, tin, tout, cr, cw, cost = _ollama(system, user, tier, max_tokens, json_mode)
    elif provider == "openrouter":
        text, tin, tout, cr, cw, cost, model = _openrouter(system, user, tier, max_tokens, json_mode)
    else:
        text, tin, tout, cr, cw, cost = _claude(system, user, tier, max_tokens)
    return LLMResult(
        text=text, model=model, tier=tier, input_tokens=tin, output_tokens=tout,
        cache_read_tokens=cr, cache_write_tokens=cw, cost_usd=round(cost, 6),
        latency_s=round(time.time() - start, 2),
    )


def _ollama(system, user, tier, max_tokens, json_mode):
    """Ollama's own API, so we can raise the context window (its default is too small for a skill)."""
    body = {
        "model": model_for(tier),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": True,
        "options": {"num_ctx": settings.ollama_num_ctx, "num_predict": max_tokens},
    }
    if json_mode:
        body["format"] = "json"  # forces valid JSON output
    # Streamed, so the read timeout limits the wait for the next token, not for the whole reply.
    # On a CPU a long reply can take far more than 15 minutes; reading the prompt alone takes a few.
    parts, data = [], {}
    try:
        with httpx.stream("POST", f"{settings.ollama_url}/api/chat", json=body,
                          timeout=httpx.Timeout(30, read=900)) as resp:
            if resp.status_code == 404:
                raise RuntimeError(f"Ollama doesn't have this model yet. Run: ollama pull {body['model']}")
            if resp.is_error:
                raise RuntimeError(f"Ollama error {resp.status_code}: {resp.read().decode(errors='replace')[:500]}")
            for line in resp.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                if data.get("error"):
                    raise RuntimeError(f"Ollama error: {data['error']}")
                parts.append(data.get("message", {}).get("content", ""))
    except httpx.ConnectError as exc:
        raise RuntimeError(f"Can't reach Ollama at {settings.ollama_url}. Is it installed and running?") from exc
    if not data.get("done"):
        raise RuntimeError("Ollama stopped before finishing its reply")
    if data.get("done_reason") == "length":
        raise RuntimeError("Ollama's reply was cut off. Raise OLLAMA_NUM_CTX in .env")
    return "".join(parts), data.get("prompt_eval_count", 0), data.get("eval_count", 0), 0, 0, 0.0


def _openrouter(system, user, tier, max_tokens, json_mode):
    """Returns the usual values plus the model that answered, which may be a backup."""
    if not settings.openrouter_api_key:
        raise RuntimeError("Set OPENROUTER_API_KEY in .env (free key from https://openrouter.ai)")
    main = model_for(tier)
    body = {
        # Reasoning models spend this budget on thinking too, so keep thinking short and leave room for it.
        "max_tokens": max_tokens * 2,
        "reasoning": {"effort": "low"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    # Free models are often busy, so try each backup, then wait and go round once more.
    backups = [m.strip() for m in settings.openrouter_model_backup.split(",") if m.strip()]
    models = list(dict.fromkeys([main, *backups]))
    errors = []
    for n, model in enumerate(models * 2):
        if n == len(models):
            time.sleep(OPENROUTER_RETRY_WAIT_S)
        try:
            resp = httpx.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                json={**body, "model": model},
                timeout=600,
            )
            if resp.status_code == 401:
                raise RuntimeError("OpenRouter rejected the key. Check OPENROUTER_API_KEY in .env")
            data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            errors.append(f"{model}: {type(exc).__name__}")
            continue
        choice = (data.get("choices") or [{}])[0]
        error = data.get("error") or choice.get("error")  # can arrive with a 200 status
        text = (choice.get("message") or {}).get("content")
        if resp.is_error or error or not text:
            errors.append(f"{model}: {resp.status_code} {error or 'empty reply'}"[:200])
            continue
        if choice.get("finish_reason") == "length":
            errors.append(f"{model}: reply was cut off at {max_tokens * 2} tokens")
            continue
        usage = data.get("usage") or {}
        return (text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                0, 0, float(usage.get("cost") or 0), model)
    raise RuntimeError("OpenRouter had no usable reply. " + " | ".join(errors))


def _claude(system, user, tier, max_tokens):
    import anthropic  # only needed for the paid Claude providers

    if settings.llm_provider == "bedrock":
        client = anthropic.AnthropicBedrock(aws_region=settings.aws_region)
    else:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    resp = client.messages.create(
        model=model_for(tier),
        max_tokens=max_tokens,
        # The system prompt (a SKILL.md) is cached, so repeat runs pay ~5% for it.
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(block.text for block in resp.content if block.type == "text")
    u = resp.usage
    cache_read = getattr(u, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(u, "cache_creation_input_tokens", 0) or 0
    p_in, p_out, p_cache = CLAUDE_PRICES[tier]
    cost = (u.input_tokens * p_in + cache_write * p_in * CACHE_WRITE_MULTIPLIER
            + cache_read * p_cache + u.output_tokens * p_out) / 1_000_000
    return text, u.input_tokens, u.output_tokens, cache_read, cache_write, cost
