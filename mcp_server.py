"""Codex-facing MCP tools for the local Nijika desktop pet."""

from __future__ import annotations

import asyncio
import errno
import os
import sqlite3
import stat
import sys
import time

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from pydantic import BaseModel, Field, StrictInt

from notification_store import NotificationStore
from notice_source import resolve_source, NoticeSource
from agent_activity import AgentActivity
from host_process import editor_host


AGENT_NAME = os.environ.get("NIJIKA_AGENT_NAME", "auto")
HOST_NAME = os.environ.get("NIJIKA_HOST_NAME", "")
try:
    EDITOR_HOST = editor_host()
except (OSError, ValueError, AttributeError):
    EDITOR_HOST = ""
mcp = MCPServer("nijika-desktop-pet")
store = NotificationStore()


def record_call(notice_id: str) -> None:
    # Optional evidence must never break delivery. No questions or credentials recorded.
    profile = os.environ.get("NIJIKA_PROFILE_ID", "")
    if profile:
        try:
            AgentActivity(store.path).record(profile, notice_id)
        except (sqlite3.Error, OSError):
            pass


def request_source(context: Context | None, agent_name=None, software=None) -> NoticeSource:
    """Resolve each request independently; never share the previous caller."""
    try:
        params = context.session.client_params
        info = getattr(params, "client_info", None) or getattr(params, "clientInfo", None)
        name = info.name if info else ""
    except (AttributeError, ValueError):
        name = ""
    source = resolve_source(AGENT_NAME, HOST_NAME, name, agent_name, software)
    # Only independent extension processes with a recognized engine may infer
    # the editor. Shared DSH runtimes and terminal-launched CLIs stay unchanged.
    # An explicit per-call host always wins.
    if not software and EDITOR_HOST and source.software in {"Codex", "Claude Code"}:
        identity = (source.software if source.agent in {"ChatGPT", "Claude"} else source.agent)
        return NoticeSource(agent_name or identity, EDITOR_HOST)
    return source


class CreatedResult(BaseModel):
    request_id: str | None
    status: str
    instruction: str
    choice: str | None = Field(default=None, exclude_if=lambda value: value is None)
    choice_description: str | None = Field(default=None, exclude_if=lambda value: value is None)
    choice_index: int | None = Field(default=None, exclude_if=lambda value: value is None)
    reply_text: str | None = Field(default=None, exclude_if=lambda value: value is None)


class ReplyResult(BaseModel):
    request_id: str
    status: str
    choice: str | None = None
    choice_description: str | None = None
    choice_index: int | None = None
    reply_text: str | None = Field(default=None, exclude_if=lambda value: value is None)


class DecisionOption(BaseModel):
    label: str = Field(max_length=20, description="Meaningful visible choice name, at most 20 display columns (about 10 Chinese characters); avoid bare A/B labels")
    description: str = Field(min_length=6, max_length=48, description="One concise sentence explaining what this choice changes or trades off")
    recommended: bool = Field(default=False, description="Mark at most one option as the recommended choice when there is a concrete reason")


def invalid_notice(error: ValueError) -> CreatedResult:
    return CreatedResult(
        request_id=None,
        status="invalid",
        instruction=f"Nothing was shown on the desktop: {error}. Shorten or correct the input and retry once.",
    )


def _wait_for_notice(request_id: str, wait_seconds: int):
    deadline = time.monotonic() + wait_seconds
    while True:
        notice = store.get(request_id)
        if notice is None or notice.status != "pending" or time.monotonic() >= deadline:
            return notice
        time.sleep(0.25)


def _created_result(notice, wait_seconds: int) -> CreatedResult:
    if notice is None:
        return CreatedResult(
            request_id=None, status="not_found",
            instruction="The request was not found. Do not resend it automatically; check the original conversation or ask in chat.",
        )
    if notice.status == "answered":
        if notice.reply_text is not None:
            instruction = (
                "Desktop reply received. Acknowledge the key points of reply_text in the original "
                "conversation, then continue this task immediately. Do not call wait_for_reply or resend the question."
            )
        else:
            instruction = (
                "Desktop choice received. Acknowledge choice or reply_text in the original conversation, "
                "then continue this task immediately. Do not call wait_for_reply or resend the question."
            )
    elif notice.status == "pending":
        instruction = (
            f"Still pending after {wait_seconds} seconds and remains queued. Do not end a task that needs "
            "this answer: call wait_for_reply on this same request_id and keep waiting within the host limit. "
            "Pending is not a decision or approval."
        )
    elif notice.status == "dismissed":
        instruction = (
            "The desktop request was dismissed without a reply. It is not approval. If the answer is still "
            "required, ask in the original conversation instead of inventing one."
        )
    else:
        instruction = (
            "The request is no longer pending and has no usable answer. Do not treat it as approval; ask in "
            "the original conversation before continuing."
        )
    return CreatedResult(**notice.result(), instruction=instruction)


def _valid_wait_seconds(value: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 45


@mcp.tool()
def show_completion(task: str, summary: str, agent_name: str | None = None,
                    software: str | None = None, context: Context = None) -> CreatedResult:
    """Send a completion with an acknowledgement and optional typed reply, never approval. Keep task free of source prefixes."""
    try:
        source = request_source(context, agent_name, software)
        notice = store.create(source.agent, task, summary, ("知道了",), software=source.software, accepts_text=True)
        record_call(notice.id)
    except ValueError as error:
        return invalid_notice(error)
    return CreatedResult(
        request_id=notice.id, status=notice.status,
        instruction="Keep this request_id in the original conversation. Read any reply_text with get_reply when the user returns; the acknowledgement alone needs no follow-up.",
    )


@mcp.tool()
def request_decision(task: str, question: str, options: list[DecisionOption],
                     agent_name: str | None = None, software: str | None = None,
                     wait_seconds: StrictInt = 45, context: Context = None) -> CreatedResult:
    """Ask a choice and wait briefly for the desktop answer. Keep task free of source prefixes."""
    if not _valid_wait_seconds(wait_seconds):
        return invalid_notice(ValueError("wait_seconds must be an integer from 0 to 45"))
    if not 2 <= len(options) <= 3:
        return invalid_notice(ValueError("request_decision requires 2–3 explained choices"))
    if isinstance(question, str) and (len(question) > 80 or question.count("\n") > 2):
        return invalid_notice(ValueError("decision questions must fit within 80 characters and 3 paragraphs"))
    if sum(option.recommended for option in options) > 1:
        return invalid_notice(ValueError("at most one choice may be recommended"))
    try:
        source = request_source(context, agent_name, software)
        notice = store.create(source.agent, task, question,
                              [option.model_dump() for option in options], software=source.software,
                              accepts_text=True)
        record_call(notice.id)
    except ValueError as error:
        return invalid_notice(error)
    return _created_result(_wait_for_notice(notice.id, wait_seconds), wait_seconds)


@mcp.tool()
def request_text_reply(task: str, question: str, agent_name: str | None = None,
                       software: str | None = None, wait_seconds: StrictInt = 45,
                       context: Context = None) -> CreatedResult:
    """Ask for a short desktop reply and wait briefly. Never use this for host approval."""
    if not _valid_wait_seconds(wait_seconds):
        return invalid_notice(ValueError("wait_seconds must be an integer from 0 to 45"))
    if isinstance(question, str) and (len(question) > 80 or question.count("\n") > 2):
        return invalid_notice(ValueError("text reply questions must fit within 80 characters and 3 paragraphs"))
    try:
        source = request_source(context, agent_name, software)
        notice = store.create(source.agent, task, question, (), software=source.software,
                              accepts_text=True)
        record_call(notice.id)
    except ValueError as error:
        return invalid_notice(error)
    return _created_result(_wait_for_notice(notice.id, wait_seconds), wait_seconds)


@mcp.tool()
def get_reply(request_id: str) -> ReplyResult:
    """Read a desktop choice or typed reply by request ID. Acknowledge the decision in the original conversation before continuing."""
    notice = store.get(request_id)
    return ReplyResult(**(notice.result() if notice else
                          {"request_id": request_id, "status": "not_found"}))


@mcp.tool()
async def wait_for_reply(request_id: str, timeout_seconds: int = 20) -> ReplyResult:
    """Wait up to 60 seconds for a desktop reply. Read choice or reply_text when answered, using the original conversation."""
    if not 1 <= timeout_seconds <= 60:
        raise ValueError("timeout_seconds must be 1–60")
    deadline = time.monotonic() + timeout_seconds
    while True:
        notice = store.get(request_id)
        if notice is None:
            return ReplyResult(request_id=request_id, status="not_found")
        if notice.status != "pending" or time.monotonic() >= deadline:
            return ReplyResult(**notice.result())
        await asyncio.sleep(0.25)


def run_stdio() -> None:
    try:
        windows_pipe = os.name == "nt" and stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode)
    except (OSError, ValueError, AttributeError):
        windows_pipe = False

    def peer_closed_stdout(error: BaseException) -> bool:
        if not isinstance(error, OSError):
            return False
        if error.errno != errno.EPIPE and not (windows_pipe and error.errno == errno.EINVAL):
            return False
        # Windows can report EINVAL when the SDK flushes its output after the
        # peer has closed the pipe. Keep failures from other code visible.
        frame = error.__traceback__
        while frame is not None:
            if (frame.tb_frame.f_globals.get("__name__") == "mcp.server.stdio"
                    and frame.tb_frame.f_code.co_name == "stdout_writer"):
                return True
            frame = frame.tb_next
        return False

    try:
        mcp.run()
    except* OSError as errors:
        _, unexpected = errors.split(peer_closed_stdout)
        if unexpected is not None:
            raise unexpected


if __name__ == "__main__":
    run_stdio()
