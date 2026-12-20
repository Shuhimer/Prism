"""OpenAI-compatible provider transport, retry policy and sanitized errors."""

import time

import requests
from fastapi import HTTPException
from urllib3.util import Timeout
from urllib3.exceptions import (
    HTTPError as TransportError,
    TimeoutError as TransportTimeout,
)

from .provider_budget import reserve_attempt


def assistant_message(response, tool_calls=None):
    # Some reasoning-compatible endpoints require their own reasoning field back
    # on subsequent tool rounds. Keep it transient; never expose it in AgentReply.
    value = {"role": "assistant", "content": response.get("content")}
    if tool_calls is not None:
        value["tool_calls"] = tool_calls
    if isinstance(response.get("reasoning_content"), str):
        value["reasoning_content"] = response["reasoning_content"]
    return value


def complete(messages, tools, deadline, *, config, safe_text, max_response):
    from ..agent_progress import check_cancelled

    check_cancelled()
    bounded_prompt = config.get("_bounded_prompt", False)
    payload = {
        "model": config["model"],
        "messages": messages,
        "stream": not bounded_prompt,
    }
    if config.get("reasoning_effort") is not None:
        payload["reasoning_effort"] = config["reasoning_effort"]
    if tools:
        payload.update(tools=tools, tool_choice="auto")
    from ... import ai_models, ai_policy
    from ... import agent_runs
    from .compaction import estimate

    reserved_tokens = estimate(messages, tools)
    admission = None
    try:

        def invoke(request_payload):
            nonlocal admission
            check_cancelled()
            # Deployment defaults are workspace models, but still obey egress policy.
            ai_policy.enforce(
                config if config.get("id") else {**config, "scope": "workspace"}
            )
            remaining = (
                deadline - time.monotonic()
                if bounded_prompt
                else config["timeout_seconds"]
            )
            if remaining <= 0:
                raise TimeoutError("Provider deadline expired")
            # Every HTTP attempt, including a stream-compatibility retry, consumes budget.
            admission = reserve_attempt(reserved_tokens)
            if config.get("id"):
                return ai_models.provider_post(
                    config,
                    request_payload,
                    deadline=deadline
                    if bounded_prompt
                    else time.monotonic() + remaining,
                )
            # Environment endpoints are deployment-controlled and may be internal.
            with requests.post(
                config["base_url"].rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + config["api_key"]},
                json=request_payload,
                timeout=Timeout(
                    total=remaining if bounded_prompt else None,
                    connect=min(10, remaining),
                    read=remaining,
                ),
                stream=True,
                allow_redirects=False,
            ) as response:
                if response.status_code != 200:
                    if bounded_prompt:
                        raise ai_models.ProviderFailure(response.status_code, b"")
                    body = bytearray()
                    for chunk in response.iter_content(4096):
                        body.extend(chunk)
                        if len(body) > max_response:
                            break
                    raise ai_models.ProviderFailure(
                        response.status_code, bytes(body).lower()
                    )
                from ..ai_stream import read_completion

                if bounded_prompt:
                    return read_completion(
                        response, remaining, max_response, hard_deadline=deadline
                    )
                return read_completion(response, remaining, max_response)

        try:
            value = invoke(payload)
        except ai_models.ProviderFailure as exc:
            # Retry once only when the provider explicitly rejects streaming.
            # Never replay requests after timeouts, partial responses or tool execution.
            if bounded_prompt or not exc.stream_rejected:
                raise
            value = invoke({**payload, "stream": False})
        from ..ai_stream import normalize_message

        message = normalize_message(value["choices"][0]["message"])
        finish_reason = value["choices"][0].get("finish_reason")
        if (
            not (message.get("content") or "").strip()
            and not (message.get("refusal") or "").strip()
            and not message.get("tool_calls")
            and finish_reason not in {"length", "content_filter"}
        ):
            raise ValueError("Empty completion")
        usage = value.get("usage") or {}
        if not isinstance(usage, dict):
            raise ValueError("Invalid usage metadata")
        message["_usage"] = {
            k: v
            for k, v in usage.items()
            if k in {"prompt_tokens", "completion_tokens", "total_tokens"}
            and type(v) is int
            and v >= 0
        }
        agent_runs.reconcile_usage(reserved_tokens, message["_usage"])
        message["_provider_model"] = (
            safe_text(value["model"])[:200]
            if isinstance(value.get("model"), str)
            else None
        )
        message["_admission"] = admission
        message["_finish_reason"] = value["choices"][0].get("finish_reason")
        return message
    except (requests.Timeout, TimeoutError, TransportTimeout):
        message = (
            "추천 질문 생성 시간이 초과되었습니다. 다시 시도해 주세요."
            if bounded_prompt
            else "AI 모델의 응답이 설정된 시간 동안 중단되었습니다. 다시 시도하거나 응답 대기 시간을 늘려 주세요."
        )
        raise HTTPException(504, message) from None
    except ai_models.ProviderFailure as exc:
        message = {
            401: "AI 서버 인증에 실패했습니다. 모델 설정의 API 토큰을 확인해 주세요.",
            403: "AI 서버가 요청 권한을 거부했습니다. 모델 접근 권한을 확인해 주세요.",
            404: "AI 서버의 모델 또는 API 경로를 찾을 수 없습니다. 모델 ID와 API 주소를 확인해 주세요.",
            429: "AI 서버의 요청 한도를 초과했습니다. 잠시 후 다시 시도해 주세요.",
            400: "AI 서버가 요청 형식을 거부했습니다. 모델의 도구·스트리밍·reasoning effort·토큰 파라미터 지원을 확인해 주세요.",
            422: "AI 서버가 요청 형식을 거부했습니다. 모델의 도구·스트리밍·reasoning effort·토큰 파라미터 지원을 확인해 주세요.",
        }.get(
            exc.status, "AI 서버에서 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
        )
        raise HTTPException(502, message) from None
    except (requests.RequestException, TransportError):
        raise HTTPException(
            502,
            "AI 서버 연결이 중단되었습니다. 연결 상태를 확인하고 다시 시도해 주세요.",
        ) from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(
            502,
            "AI 응답의 JSON 또는 스트림 형식이 올바르지 않거나 응답이 끝나기 전에 연결이 종료되었습니다. 다시 시도해 주세요.",
        ) from None
    except HTTPException as exc:
        if exc.status_code in {403, 404, 409, 429}:
            raise
        raise HTTPException(
            502, "AI 서버 연결 정책 또는 요청 설정을 확인해 주세요."
        ) from None
