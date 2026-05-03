#!/usr/bin/env python3
"""
Smoke-test Gemini REST (generateContent) and Gemini Live API (WebSocket).

Uses the same API key as the app: GEMINI_API_KEY from environment or .env.

Run:
  python test_llm.py
  python test_llm.py --list          # list models that support generateContent (filtered)
  python test_llm.py --no-live       # skip WebSocket Live tests
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from typing import Any

# Load .env before reading GEMINI_API_KEY
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

try:
    import google.generativeai as genai
except ImportError as e:
    print("Missing google-generativeai. Install with: pip install google-generativeai")
    raise SystemExit(1) from e

try:
    import websockets
except ImportError:
    websockets = None  # type: ignore

# --- Models to probe (REST: generateContent) ---
# Google names "Gemini 3" not "3.0"; we include aliases people say as "3.0".
GENERATE_CONTENT_MODELS: list[tuple[str, str]] = [
    ("gemini-3.1-flash-lite-preview", "3.1 Flash-Lite preview (STT->text: good speed/cost)"),
    # There is no separate gemini-3.1-flash-preview text model on the API today; use 3-flash-preview.
    ("gemini-3.1-flash-preview", "3.1 Flash preview text (expect 404 until Google exposes it)"),
    ("gemini-3-flash-preview", "3 Flash preview (Gemini 3 series; people often say '3.0' Flash)"),
    ("gemini-3-flash-lite-preview", "3 Flash-Lite preview (if exposed)"),
    ("gemini-3-flash", "3 Flash alias without -preview (often 404)"),
    ("gemini-3-pro-preview", "3 Pro preview (check deprecations)"),
    ("gemini-3.1-pro-preview", "3.1 Pro preview (higher quality, slower/costlier)"),
    ("gemini-2.5-flash", "2.5 Flash stable"),
    ("gemini-2.5-flash-lite", "2.5 Flash-Lite stable"),
    ("gemini-2.5-flash-image", "2.5 Flash Image (image gen; listed for completeness)"),
]

# --- Live API (WebSocket): per https://ai.google.dev/gemini-api/docs/live-api/get-started-websocket
LIVE_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)

LIVE_MODELS: list[tuple[str, str]] = [
    ("gemini-3.1-flash-live-preview", "3.1 Flash Live (preview)"),
    ("gemini-2.5-flash-native-audio-preview-12-2025", "2.5 Flash native audio / Live Dec 2025"),
]


def _normalize_model_name(name: str) -> str:
    name = name.strip()
    if name.startswith("models/"):
        return name[len("models/") :]
    return name


def test_generate_content(api_key: str, model_id: str, label: str) -> dict[str, Any]:
    """One minimal generateContent call."""
    mid = _normalize_model_name(model_id)
    result: dict[str, Any] = {"model": mid, "label": label, "ok": False}
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(model_name=mid)
        resp = model.generate_content(
            "Reply with exactly one word: OK",
            generation_config={"max_output_tokens": 512, "temperature": 0.1},
        )
        text = ""
        try:
            text = (getattr(resp, "text", None) or "").strip()
        except ValueError:
            # e.g. empty candidate (thinking-only, safety, or MAX_TOKENS on thoughts)
            parts_summary = []
            for cand in getattr(resp, "candidates", None) or []:
                fin = getattr(cand, "finish_reason", None)
                parts_summary.append(f"finish_reason={fin!r}")
                content = getattr(cand, "content", None)
                if content and getattr(content, "parts", None):
                    for p in content.parts:
                        if getattr(p, "text", None):
                            text += p.text
            text = text.strip()
            if not text:
                result["candidate_debug"] = parts_summary or "no candidates"
        result["ok"] = bool(text)
        result["snippet"] = text[:200] if text else str(resp)[:300]
        if not text and getattr(resp, "prompt_feedback", None):
            result["prompt_feedback"] = str(resp.prompt_feedback)
        if not text and not result.get("error"):
            fb = getattr(resp, "prompt_feedback", None)
            cands = getattr(resp, "candidates", None) or []
            result["error"] = "empty text in response"
            if fb:
                result["error"] += f"; prompt_feedback={fb!r}"
            if cands:
                result["error"] += f"; candidates={len(cands)} first_finish={getattr(cands[0], 'finish_reason', None)!r}"
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
    return result


def _print_generate_results(rows: list[dict[str, Any]]) -> None:
    print("\n=== generateContent (REST via google-generativeai) ===\n")
    for r in rows:
        status = "OK" if r.get("ok") else "FAIL"
        print(f"[{status}] {r['model']}")
        print(f"       {r.get('label', '')}")
        if r.get("ok"):
            print(f"       response: {r.get('snippet', '')!r}")
        else:
            print(f"       {r.get('error', r.get('prompt_feedback', 'unknown'))}")
        print()


async def test_live_websocket(api_key: str, model_id: str, label: str, timeout_s: float = 20.0) -> dict[str, Any]:
    """
    Open Live WebSocket, send official 'config' handshake, wait for setupComplete.
    Uses AUDIO modality as in Google's get-started doc.
    """
    mid = _normalize_model_name(model_id)
    out: dict[str, Any] = {"model": mid, "label": label, "ok": False}
    if websockets is None:
        out["error"] = "websockets package not installed (pip install websockets)"
        return out

    url = f"{LIVE_WS_URL}?key={api_key}"
    # Wire format uses top-level "setup" (see Live API reference). Some docs show "config"
    # for newer SDKs; the v1beta WebSocket expects "setup".
    setup_message = {
        "setup": {
            "model": f"models/{mid}",
            "generationConfig": {
                "responseModalities": ["AUDIO"],
            },
            "systemInstruction": {"parts": [{"text": "You are a helpful assistant."}]},
        }
    }

    try:
        loop = asyncio.get_running_loop()
        async with websockets.connect(
            url,
            open_timeout=timeout_s,
            close_timeout=5,
        ) as ws:
            await ws.send(json.dumps(setup_message))
            deadline = loop.time() + timeout_s
            max_messages = 30
            for _ in range(max_messages):
                if loop.time() >= deadline:
                    break
                raw = await asyncio.wait_for(ws.recv(), timeout=max(1.0, deadline - loop.time()))
                msg = json.loads(raw) if isinstance(raw, str) else json.loads(raw.decode("utf-8"))
                if "error" in msg:
                    out["error"] = json.dumps(msg["error"])
                    return out
                if msg.get("setupComplete") is not None:
                    # After setupComplete, client must send a `clientContent` with `turnComplete` True 
                    # if they are expected to start, OR wait. In Live API, setup is sufficient for streaming audio.
                    out["ok"] = True
                    out["handshake"] = "setupComplete received"
                    return out
                # Some stacks nest differently; treat any top-level success hint
                if "setup_complete" in msg:
                    out["ok"] = True
                    out["handshake"] = str(msg)[:500]
                    return out
                # keep draining until setupComplete or we time out
                out.setdefault("early_messages", []).append(list(msg.keys())[:12])
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    if not out.get("error") and not out.get("ok"):
        out["error"] = "timeout: no setupComplete (see early_messages if any)"
    return out


def run_list_models(api_key: str, needle: str | None) -> None:
    genai.configure(api_key=api_key)
    print("\n=== Models supporting generateContent (name contains filter) ===\n")
    needle_l = (needle or "").lower()
    count = 0
    for m in genai.list_models():
        methods = list(getattr(m, "supported_generation_methods", []) or [])
        if "generateContent" not in methods:
            continue
        name = getattr(m, "name", "") or ""
        short = name.replace("models/", "")
        if needle_l and needle_l not in short.lower():
            continue
        print(short)
        count += 1
    print(f"\nTotal listed: {count}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Test Gemini REST + Live WebSocket")
    parser.add_argument("--list", action="store_true", help="List generateContent models (optional --needle)")
    parser.add_argument("--needle", default="", help="Substring filter for --list")
    parser.add_argument("--no-live", action="store_true", help="Skip Live WebSocket tests")
    parser.add_argument("--timeout", type=float, default=20.0, help="Per Live connection timeout (seconds)")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("Set GEMINI_API_KEY in .env or the environment.")
        return 1

    if args.list:
        run_list_models(api_key, args.needle or None)
        return 0

    rows = []
    for mid, label in GENERATE_CONTENT_MODELS:
        rows.append(test_generate_content(api_key, mid, label))
    _print_generate_results(rows)

    if not args.no_live:
        if websockets is None:
            print("=== Live API (WebSocket) ===\n")
            print("SKIP: install websockets (pip install websockets)\n")
        else:
            print("=== Live API (WebSocket handshake -> setupComplete) ===\n")

            async def _run_all_live() -> None:
                for mid, label in LIVE_MODELS:
                    r = await test_live_websocket(api_key, mid, label, timeout_s=args.timeout)
                    status = "OK" if r.get("ok") else "FAIL"
                    print(f"[{status}] {r['model']} - {r.get('label', '')}")
                    if r.get("ok"):
                        print(f"       {r.get('handshake', '')}")
                    else:
                        print(f"       {r.get('error', 'unknown')}")
                    if r.get("early_messages"):
                        print(f"       message key traces: {r['early_messages'][:5]}")
                    print()

            asyncio.run(_run_all_live())
    else:
        print("(Skipped Live tests: --no-live)\n")

    ok_any = any(r.get("ok") for r in rows)
    print("Summary: at least one generateContent model worked." if ok_any else "Summary: no generateContent model succeeded — check errors above.")
    return 0 if ok_any else 2


if __name__ == "__main__":
    sys.exit(main())
