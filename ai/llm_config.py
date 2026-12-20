"""
GIKFix Shared LLM & Vision Configuration
Single source of truth for Gemini model settings, API keys, timeouts,
thinking level, and optional YOLO detector configuration.
Loads environment variables (and an optional local .env file) with zero
external dependencies. Never hardcode API keys in source files.
"""

import os
from typing import Dict, Any, List

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE_PATH = os.path.join(PROJECT_ROOT, ".env")
CONFIG_PATH = os.path.join(PROJECT_ROOT, "gemini_config.json")

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GEMINI_DISPLAY_NAME = "Gemini 3.8 Flash"
DEFAULT_TIMEOUT_SECONDS = 25


def _load_dotenv_if_present() -> None:
    """Minimal stdlib .env loader (does not override existing env vars)."""
    if not os.path.exists(ENV_FILE_PATH):
        return
    try:
        with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


_load_dotenv_if_present()


def get_api_key() -> str:
    """Retrieves Gemini API key from environment variables or local gitignored config."""
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if key and key.strip():
        return key.strip()

    if os.path.exists(CONFIG_PATH):
        try:
            import json
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                return str(cfg.get("gemini_api_key", "")).strip()
        except Exception:
            pass
    return ""


def set_api_key(api_key: str) -> None:
    """Persists a user-supplied Gemini API key in local gitignored gemini_config.json."""
    import json
    cfg: Dict[str, Any] = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
    cfg["gemini_api_key"] = api_key.strip()
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def get_gemini_model() -> str:
    """Returns the configured primary Gemini model name."""
    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
    return model or DEFAULT_GEMINI_MODEL


def get_model_display_name(model: str = None) -> str:
    """Converts a model ID like 'gemini-3.8-flash' into a readable badge label."""
    m = (model or get_gemini_model()).strip()
    if m == DEFAULT_GEMINI_MODEL:
        return DEFAULT_GEMINI_DISPLAY_NAME
    return m.replace("-", " ").title()


def get_fallback_models(primary: str = None) -> List[str]:
    """Returns deduplicated model fallback order (env-configurable)."""
    primary_model = (primary or get_gemini_model()).strip()
    extra_raw = os.environ.get("GEMINI_FALLBACK_MODELS", "")
    extras = [m.strip() for m in extra_raw.split(",") if m.strip()]
    ordered = [primary_model] + extras
    return list(dict.fromkeys(ordered))


def get_thinking_level() -> str:
    """
    Returns optional Gemini 3.x thinking level ('minimal', 'low', 'medium', 'high').
    Empty string omits thinkingConfig from the payload.
    """
    level = os.environ.get("GEMINI_THINKING_LEVEL", "low").strip().lower()
    if level in ("minimal", "low", "medium", "high"):
        return level
    return ""


def get_timeout_seconds() -> int:
    """Returns HTTP request timeout for Gemini REST calls."""
    raw = os.environ.get("GEMINI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)).strip()
    try:
        return max(5, min(120, int(raw)))
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def get_yolo_config() -> Dict[str, Any]:
    """Returns optional YOLO detector configuration, preferring custom-trained GIKFix weights."""
    raw_conf = os.environ.get("YOLO_CONF_THRESHOLD", "0.25").strip()
    try:
        conf = max(0.05, min(0.95, float(raw_conf)))
    except ValueError:
        conf = 0.25

    custom_weights = os.path.join(PROJECT_ROOT, "vision", "models", "gikfix_maintenance_yolo.pt")
    default_model = custom_weights if os.path.exists(custom_weights) else os.path.join(PROJECT_ROOT, "yolo11n.pt")
    env_model = os.environ.get("YOLO_MODEL_PATH", "").strip()
    model_path = env_model if env_model else default_model

    return {
        "backend": os.environ.get("YOLO_BACKEND", "auto").strip().lower(),
        "model_path": model_path,
        "custom_model_path": custom_weights,
        "custom_model_trained": os.path.exists(custom_weights),
        "conf_threshold": conf,
        "img_size": int(os.environ.get("YOLO_IMG_SIZE", "320" if os.path.exists(custom_weights) else "640") or 320),
    }


def get_llm_status() -> Dict[str, Any]:
    """Returns non-secret runtime LLM configuration snapshot."""
    key = get_api_key()
    has_key = bool(key and len(key) > 5)
    model = get_gemini_model()
    return {
        "has_gemini_key": has_key,
        "masked_key": f"{key[:6]}...{key[-4:]}" if has_key else "",
        "active_model": model,
        "display_name": get_model_display_name(model),
        "fallback_models": get_fallback_models(model),
        "thinking_level": get_thinking_level() or "default",
        "timeout_seconds": get_timeout_seconds(),
    }
