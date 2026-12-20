"""Track execution limits and model context usage for one chat slice."""

import time

from . import compaction
from .provider import assistant_message

MAX_CALLS = 24
MAX_ROUNDS = 12
DURABLE_SLICE_ROUNDS = 6


class RunBudget:
    """Keep transient counters and the retry count restored from a checkpoint."""

    def __init__(self, config, *, durable, max_calls, max_rounds, slice_rounds):
        self.config = config
        self.durable = durable
        self.max_calls = max_calls
        self.rounds = slice_rounds if durable else max_rounds
        self.output_retries = 0
        self._calls = 0
        self._context_usage = None

    def deadline(self):
        return time.monotonic() + self.config["timeout_seconds"]

    def should_warn(self, round_index):
        return not self.durable and round_index == self.rounds - 2

    def consume_tool_call(self):
        self._calls += 1
        return self.durable or self._calls <= self.max_calls

    def legacy_analysis_limit(self, continuation_round):
        return not self.durable and continuation_round >= 8

    def job_limit_reached(self, job_count):
        return not self.durable and job_count >= 3

    def retry_truncated_response(self, round_index):
        if self.output_retries >= 2 or (
            not self.durable and round_index >= self.rounds - 1
        ):
            return False
        self.output_retries += 1
        return True

    def note_complete_response(self):
        if self.durable:
            self.output_retries = 0

    def hourly_retry_after(self, error):
        headers = error.headers or {}
        if (
            self.durable
            and error.status_code == 429
            and headers.get("X-Prism-Error-Code") == "ai_hourly_limit"
        ):
            return int(headers["Retry-After"])
        return None

    def compaction_reason(self, round_index, history_length, messages, schemas):
        if round_index == 0 and history_length >= 510:
            return "Summarizing before the conversation history limit."
        if compaction.needs_compaction(
            messages, schemas, self.config, self._context_usage
        ):
            return "Summarizing task context at the 80% budget threshold."
        return None

    def reset_context_usage(self):
        self._context_usage = None

    def observe_usage(self, response, messages, schemas):
        usage = response.get("_usage", {})
        prompt_tokens = usage.get("prompt_tokens")
        if not isinstance(prompt_tokens, int) or prompt_tokens <= 0:
            return

        generated = usage.get("completion_tokens")
        if (
            type(generated) is int
            and generated >= 0
            and response.get("_finish_reason") != "length"
        ):
            # Count the generated assistant turn once. Estimate later tool
            # results from the increase in serialized size.
            assistant = assistant_message(response, response.get("tool_calls"))
            tokens = prompt_tokens + generated
            size = compaction.wire_size([*messages, assistant], schemas)
        else:
            tokens = prompt_tokens
            size = compaction.wire_size(messages, schemas)
        self._context_usage = {
            "tokens": tokens,
            "bytes": size,
            "image_tokens": compaction.image_tokens(messages),
        }
