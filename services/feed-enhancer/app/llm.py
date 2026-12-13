"""Model calls through Ollama, driven by versioned profiles (profiles.yaml + prompts/)."""
import hashlib
import json
import os
import time
import urllib.request

import yaml

from . import text

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://ollama:11434")
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_FILE = os.environ.get("PROFILES_FILE", os.path.join(APP_DIR, "profiles.yaml"))

SCHEMA = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "summary": {"type": "string"}},
    "required": ["title", "summary"],
}


def load_profiles():
    with open(PROFILES_FILE, encoding="utf-8") as f:
        profiles = yaml.safe_load(f)["profiles"]
    for name, p in profiles.items():
        with open(os.path.join(APP_DIR, p["prompt"]), encoding="utf-8") as f:
            p["prompt_text"] = f.read()
        fingerprint = json.dumps([p["model"], p["prompt_text"], p.get("options", {})], sort_keys=True)
        p["hash"] = hashlib.sha256(fingerprint.encode()).hexdigest()[:12]
        p["name"] = name
    return profiles


def chat(profile, prompt):
    body = json.dumps({
        "model": profile["model"],
        "stream": False,
        "format": SCHEMA,
        "messages": [{"role": "user", "content": prompt}],
        "options": profile.get("options", {}),
    }).encode()
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.loads(json.load(resp)["message"]["content"])


def rewrite(profile, title_rest, tag, body_text):
    """Return {title, summary, fallback, latency_ms, error}. Never raises: falls back to a code-only fix."""
    title_in = title_rest
    if profile.get("lowercase_input") and text.is_shouting(title_rest):
        # small models copy all-caps input; give them sentence case and ask only to restore proper nouns
        title_in = text.sentence_case(title_rest)
    prompt = (profile["prompt_text"]
              .replace("{title}", title_in)
              .replace("{text}", body_text[: int(profile.get("max_input_chars", 1500))]))
    start = time.monotonic()
    try:
        result = text.validate(chat(profile, prompt), tag)
        result.update(fallback=0, error="")
    except Exception as exc:  # model down, bad JSON, failed checks
        result = text.fallback(title_rest, body_text)
        result.update(fallback=1, error=str(exc)[:200])
    result["latency_ms"] = int((time.monotonic() - start) * 1000)
    return result
