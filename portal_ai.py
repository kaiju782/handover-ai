"""포털 AI 호출부 — 지금은 Claude · Gemini · GPT API 키로 임시 운용한다.

최종적으로는 AWS Quick 기업 요금제로 옮긴다. 그때는 이 파일의 ask() 안쪽만
AWS Quick 호출로 바꾸면 되고, 화면(app.py)과 저장소(portal_db.py)는 그대로 둔다.
"""
from __future__ import annotations

import requests

TIMEOUT = 90

PROVIDERS = {
    "Claude": {
        "label": "Claude (Anthropic)",
        "default_model": "claude-sonnet-4-5",
        "key_url": "https://console.anthropic.com/settings/keys",
    },
    "Gemini": {
        "label": "Gemini (Google)",
        "default_model": "gemini-3.5-flash-lite",
        "key_url": "https://aistudio.google.com/apikey",
    },
    "GPT": {
        "label": "GPT (OpenAI)",
        "default_model": "gpt-4o-mini",
        "key_url": "https://platform.openai.com/api-keys",
    },
}


class AIError(RuntimeError):
    """화면에 그대로 보여 줄 수 있는 한국어 오류 메시지."""


def _json(resp: requests.Response) -> dict:
    try:
        data = resp.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _dig(data: dict, *keys):
    cur = data
    for key in keys:
        if isinstance(cur, dict):
            cur = cur.get(key)
        else:
            return None
    return cur if isinstance(cur, str) and cur else None


def _explain(provider: str, status: int, detail: str | None) -> str:
    if status in (401, 403):
        msg = "API 키가 올바르지 않거나 권한이 없습니다."
    elif status == 429:
        msg = "요청 한도(크레딧·호출 수)를 넘었습니다. 잠시 뒤 다시 시도해 주세요."
    elif status == 404:
        msg = "모델 이름을 찾지 못했습니다. 왼쪽 사이드바의 모델명을 확인해 주세요."
    elif status == 400:
        if detail and "api key" in detail.lower():
            msg = "API 키가 올바르지 않거나 권한이 없습니다."
        else:
            msg = "요청 형식이 맞지 않습니다. 모델명과 API 키를 확인해 주세요."
    elif status >= 500:
        msg = f"{provider} API 서버가 잠시 문제를 겪고 있습니다. 조금 뒤 다시 시도해 주세요."
    else:
        msg = f"{provider} API가 오류를 돌려줬습니다 (HTTP {status})."
    if detail:
        msg += f" · {detail[:200]}"
    return msg


def ask(
    provider: str,
    api_key: str,
    model: str,
    system: str,
    prompt: str,
    max_tokens: int = 1200,
) -> str:
    """고른 제공자에게 질문 하나를 보내고 답변 글을 돌려준다."""
    api_key = (api_key or "").strip()
    model = (model or "").strip()
    if not api_key:
        raise AIError("API 키가 비어 있습니다. 왼쪽 사이드바의 AI 설정에서 넣어 주세요.")
    if not model:
        raise AIError("모델 이름이 비어 있습니다. 왼쪽 사이드바의 AI 설정에서 넣어 주세요.")

    try:
        if provider == "Claude":
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": max_tokens,
                    "system": system,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=TIMEOUT,
            )
            data = _json(resp)
            if resp.status_code >= 400:
                raise AIError(_explain("Claude", resp.status_code, _dig(data, "error", "message")))
            text = "".join(
                part.get("text", "")
                for part in (data.get("content") or [])
                if isinstance(part, dict) and part.get("type") == "text"
            ).strip()

        elif provider == "Gemini":
            resp = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": api_key, "content-type": "application/json"},
                json={
                    "system_instruction": {"parts": [{"text": system}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"maxOutputTokens": max_tokens},
                },
                timeout=TIMEOUT,
            )
            data = _json(resp)
            if resp.status_code >= 400:
                raise AIError(_explain("Gemini", resp.status_code, _dig(data, "error", "message")))
            candidates = data.get("candidates") or []
            text = ""
            if candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text = "".join(
                    part.get("text", "") for part in parts if isinstance(part, dict)
                ).strip()
                if not text:
                    reason = candidates[0].get("finishReason") or "알 수 없음"
                    raise AIError(f"Gemini가 답변을 만들지 못했습니다 (사유: {reason}).")

        else:  # GPT (OpenAI)
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "content-type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": max_tokens,
                },
                timeout=TIMEOUT,
            )
            data = _json(resp)
            if resp.status_code >= 400:
                raise AIError(_explain("GPT", resp.status_code, _dig(data, "error", "message")))
            choices = data.get("choices") or []
            text = ""
            if choices:
                text = ((choices[0].get("message") or {}).get("content") or "").strip()

    except requests.Timeout as exc:
        raise AIError("AI 응답이 오래 걸려 멈췄습니다. 잠시 뒤 다시 시도해 주세요.") from exc
    except requests.RequestException as exc:
        raise AIError(f"AI 서버에 연결하지 못했습니다. 네트워크를 확인해 주세요. ({exc})") from exc

    if not text:
        raise AIError("AI가 빈 답변을 돌려줬습니다. 잠시 뒤 다시 시도해 주세요.")
    return text
