"""Exercise the official MCP client against the real tool declarations."""

import tempfile
import unittest
import asyncio
import os
from pathlib import Path
from unittest.mock import patch

from mcp import Client
from mcp.types import Implementation

import mcp_server
from notification_store import NotificationStore
from agent_activity import AgentActivity


class MCPProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_editor_agent_labels_are_per_call_and_replies_remain_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            isolated = NotificationStore(Path(directory) / "notices.sqlite3")
            with patch.object(mcp_server, "store", isolated), \
                    patch.object(mcp_server, "EDITOR_HOST", ""), \
                    patch.object(mcp_server, "AGENT_NAME", "auto"), \
                    patch.object(mcp_server, "HOST_NAME", ""):
                async with Client(mcp_server.mcp, client_info=Implementation(name="dsh-mcp-client", version="test")) as client:
                    ids = []
                    for identity in ("Codex", "Claude Code", "DSH", "CodeBuddy"):
                        result = await client.call_tool("request_decision", {
                            "task": "同一个任务", "question": "先核对哪项？",
                            "agent_name": identity, "software": "VS Code",
                            "wait_seconds": 0,
                            "options": [{"label": "配置", "description": "先检查当前配置文件。"},
                                        {"label": "来源", "description": "先检查当前气泡来源。"}]})
                        notice = isolated.get(result.structured_content["request_id"])
                        self.assertEqual((notice.agent, notice.software), (identity, "VS Code"))
                        ids.append(notice.id)
                    self.assertEqual(len(set(ids)), 4)
                    for index, request_id in enumerate(reversed(ids)):
                        isolated.answer(request_id, index % 2)
                        reply = await client.call_tool("get_reply", {"request_id": request_id})
                        self.assertEqual(reply.structured_content["choice_index"], index % 2)
                    result = await client.call_tool("show_completion", {"task": "后端验证", "summary": "来源不应被前一次调用覆盖。"})
                    notice = isolated.get(result.structured_content["request_id"])
                    self.assertEqual((notice.agent, notice.software), ("Agent", "DSH"))

    async def test_dsh_rejects_stale_codex_agent_label_but_keeps_real_model(self):
        with tempfile.TemporaryDirectory() as directory:
            isolated = NotificationStore(Path(directory) / "notices.sqlite3")
            with patch.object(mcp_server, "store", isolated), \
                    patch.object(mcp_server, "EDITOR_HOST", ""), \
                    patch.object(mcp_server, "AGENT_NAME", "auto"), \
                    patch.object(mcp_server, "HOST_NAME", ""):
                async with Client(mcp_server.mcp, client_info=Implementation(name="dsh-mcp-client", version="test")) as client:
                    stale = await client.call_tool("show_completion", {
                        "task": "来源修复", "summary": "验证错误来源会被纠正。",
                        "agent_name": "Codex", "software": "DSH",
                    })
                    stale_notice = isolated.get(stale.structured_content["request_id"])
                    self.assertEqual((stale_notice.agent, stale_notice.software), ("Agent", "DSH"))
                    genuine = await client.call_tool("show_completion", {
                        "task": "来源保留", "summary": "验证明确模型来源会保留。",
                        "agent_name": "DeepSeek", "software": "DSH",
                    })
                    genuine_notice = isolated.get(genuine.structured_content["request_id"])
                    self.assertEqual((genuine_notice.agent, genuine_notice.software), ("DeepSeek", "DSH"))

    async def test_profile_activity_is_recorded_only_by_successful_host_notice(self):
        with tempfile.TemporaryDirectory() as directory:
            isolated = NotificationStore(Path(directory) / "notices.sqlite3")
            profile = "f" * 32
            activity = AgentActivity(isolated.path)
            with patch.object(mcp_server, "store", isolated), patch.dict(os.environ, {"NIJIKA_PROFILE_ID": profile}):
                async with Client(mcp_server.mcp, client_info=Implementation(name="gemini-cli", version="test")) as client:
                    await client.list_tools()
                    self.assertFalse(activity.snapshot(profile)["called"])
                    result = await client.call_tool("request_decision", {"task":"宿主验证", "question":"先核对哪项？", "wait_seconds":0, "options":[
                        {"label":"配置", "description":"先核对客户端配置位置。"},
                        {"label":"气泡", "description":"先核对桌面消息与回执。"}]})
                    notice_id = result.structured_content["request_id"]
                    self.assertTrue(activity.snapshot(profile)["called"])
                    self.assertFalse(activity.snapshot(profile)["answered"])
                    isolated.answer(notice_id, 1)
                    reply = await client.call_tool("get_reply", {"request_id":notice_id})
                    self.assertEqual(reply.structured_content["choice"], "气泡")
                    self.assertTrue(activity.snapshot(profile)["answered"])
                    with patch("mcp_server.AgentActivity", side_effect=OSError("unavailable")):
                        notice = await client.call_tool("show_completion", {"task":"降级测试","summary":"验证记录失败仍可发送。"})
                        self.assertEqual(notice.structured_content["status"], "pending")

    async def test_known_callers_correct_stale_labels_without_overriding_custom_or_work(self) -> None:
        cases = [
            ("DSH", "codex-mcp-client", "ChatGPT", "Codex"),
            ("Codex", "@deepseek-ai/dsh-mcp-client", "Agent", "DSH"),
            ("DSH", "claude-code", "Claude", "Claude Code"),
            ("Work", "codex-mcp-client", "ChatGPT", "Work"),
            ("My research agent", "codex-mcp-client", "My research agent", "Codex"),
            ("DSH", "codex-mcp-client-extra", "Agent", "DSH"),
            ("DSH", "unknown-client", "Agent", "DSH"),
            ("Claude code", "gemini-cli", "Gemini", "Gemini CLI"),
            ("DSH", "copilot-cli", "Copilot", "Copilot CLI"),
            ("DSH", "workbuddy", "Agent", "WorkBuddy"),
            ("DSH", "workbuddy-ai", "Agent", "WorkBuddy AI"),
            ("DSH", "claude-desktop", "Claude", "Claude Desktop"),
            ("auto", "grok-cli", "Grok", "Grok Build"),
            ("auto", "grok-shell-nijika-pet", "Grok", "Grok Build"),
            ("auto", "cursor-agent", "Agent", "Cursor"),
            ("auto", "antigravity", "Agent", "Antigravity"),
            ("auto", "codebuddy", "Agent", "CodeBuddy"),
            ("auto", "openmausbot", "Agent", "OpenMausBot"),
            ("auto", "openclaw", "Agent", "OpenClaw"),
            ("auto", "vscode", "Agent", "VS Code"),
            ("auto", "obsidian", "Agent", "Obsidian"),
            ("auto", "dsh-mcp-client", "Agent", "DSH"),
            ("Agent", "dsh-mcp-client", "Agent", "DSH"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            isolated = NotificationStore(Path(directory) / "notices.sqlite3")
            with patch.object(mcp_server, "store", isolated):
                for configured, caller, expected, software in cases:
                    with self.subTest(configured=configured, caller=caller), patch.object(mcp_server, "AGENT_NAME", configured), patch.object(mcp_server, "HOST_NAME", ""):
                        async with Client(mcp_server.mcp, client_info=Implementation(name=caller, version="test")) as client:
                            tools = await client.list_tools()
                            complete = next(tool for tool in tools.tools if tool.name == "show_completion")
                            self.assertEqual(set(complete.model_dump(by_alias=True)["inputSchema"]["properties"]),
                                             {"task", "summary", "agent_name", "software"})
                            created = await client.call_tool("show_completion", {"task":"来源检查", "summary":"已完成隔离来源检查。"})
                            self.assertEqual(isolated.get(created.structured_content["request_id"]).agent, expected)
                            self.assertEqual(isolated.get(created.structured_content["request_id"]).software, software)
                            decision = await client.call_tool("request_decision", {"task":"来源选择", "question":"先检查哪项？", "wait_seconds":0, "options":[
                                {"label":"界面", "description":"先检查当前界面交互结果。"},
                                {"label":"来源", "description":"先检查当前通知来源结果。"}]})
                            self.assertEqual(isolated.get(decision.structured_content["request_id"]).agent, expected)

    async def test_concurrent_clients_keep_their_own_source(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            isolated = NotificationStore(Path(directory) / "notices.sqlite3")
            with patch.object(mcp_server, "store", isolated), patch.object(mcp_server, "AGENT_NAME", "DSH"), patch.object(mcp_server, "HOST_NAME", ""):
                async with Client(mcp_server.mcp, client_info=Implementation(name="codex-mcp-client", version="test")) as codex:
                    async with Client(mcp_server.mcp, client_info=Implementation(name="@deepseek-ai/dsh-mcp-client", version="test")) as dsh:
                        results = await asyncio.gather(
                            codex.call_tool("show_completion", {"task":"并发检查一", "summary":"第一条隔离检查。"}),
                            dsh.call_tool("show_completion", {"task":"并发检查二", "summary":"第二条隔离检查。"}),
                        )
                        self.assertEqual([isolated.get(result.structured_content["request_id"]).agent for result in results],
                                         ["ChatGPT", "Agent"])

    async def test_choice_width_returns_actionable_retry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    invalid = await client.call_tool(
                        "request_decision",
                        {"task": "显示方式", "question": "请选择", "options": [
                            {"label": "自动隐藏后重新打开查看", "description": "提醒自动收起，可稍后重新打开查看。"},
                            {"label": "保留到手动关闭", "description": "提醒一直显示，直到你手动关闭。"},
                        ]},
                    )
                    self.assertFalse(invalid.is_error)
                    self.assertEqual(invalid.structured_content["status"], "invalid")
                    self.assertIsNone(invalid.structured_content["request_id"])
                    self.assertIn("20 display columns", invalid.structured_content["instruction"])
                    self.assertIsNone(mcp_server.store.next_pending())
                    too_long = await client.call_tool(
                        "request_decision",
                        {"task": "文案审阅", "question": "文" * 81, "options": [
                            {"label": "接受文案", "description": "采用当前短文案，无需回聊天确认。"},
                            {"label": "需要修改", "description": "暂不定稿，稍后说明修改要求。"},
                        ]},
                    )
                    self.assertEqual(too_long.structured_content["status"], "invalid")
                    self.assertIsNone(mcp_server.store.next_pending())
                    corrected = await client.call_tool(
                        "request_decision",
                        {"task": "显示方式", "question": "请选择", "wait_seconds": 0, "options": [
                            {"label": "30秒后自动收起", "description": "减少桌面占用，但提醒可能被错过。"},
                            {"label": "保留到手动关闭", "description": "提醒一直显示，直到你手动关闭。"},
                        ]},
                    )
                    self.assertEqual(corrected.structured_content["status"], "pending")
                    self.assertIsNotNone(corrected.structured_content["request_id"])
            finally:
                mcp_server.store = previous

    async def test_codex_tool_to_desktop_reply(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    tools = await client.list_tools()
                    self.assertIn("request_decision", {tool.name for tool in tools.tools})
                    unexplained = await client.call_tool(
                        "request_decision",
                        {"task": "下一步", "question": "请选择", "options": ["方案A", "方案B"]},
                    )
                    self.assertTrue(unexplained.is_error)
                    created = await client.call_tool(
                        "request_decision",
                        {"task": "下一步", "question": "采用哪个方案？", "wait_seconds": 0,
                         "options": [
                             {"label": "保留现状", "description": "不改动作，先验证提醒流程。", "recommended": True},
                             {"label": "增强动作", "description": "增加弹跳，让提醒更加醒目。"},
                         ]},
                    )
                    self.assertIsNotNone(created.structured_content, repr(created))
                    request_id = created.structured_content["request_id"]
                    self.assertEqual(mcp_server.store.next_pending().id, request_id)
                    self.assertEqual(mcp_server.store.get(request_id).choice_recommended,
                                     (True, False))
                    mcp_server.store.answer(request_id, 1)
                    reply = await client.call_tool("get_reply", {"request_id": request_id})
                    self.assertEqual(reply.structured_content["choice"], "增强动作")
                    self.assertIn("弹跳", reply.structured_content["choice_description"])
                    self.assertEqual(reply.structured_content["status"], "answered")
                    self.assertNotIn("reply_text", reply.structured_content)
                    completed = await client.call_tool(
                        "show_completion", {"task": "任务完成", "summary": "请查看成果"}
                    )
                    finished_id = completed.structured_content["request_id"]
                    self.assertEqual(mcp_server.store.get(finished_id).choices,
                                     ("知道了",))
                    self.assertTrue(mcp_server.store.get(finished_id).accepts_text)
                    self.assertTrue(mcp_server.store.answer_text(finished_id, "请再确认安装包。"))
                    completed_reply = await client.call_tool("get_reply", {"request_id": finished_id})
                    self.assertEqual(completed_reply.structured_content["reply_text"], "请再确认安装包。")
                    self.assertIsNone(completed_reply.structured_content["choice"])
                    self.assertIsNone(mcp_server.store.answer(finished_id, 0).selected_index)
            finally:
                mcp_server.store = previous

    async def test_text_reply_survives_timeout_and_returns_to_same_id(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    created = await client.call_tool("request_text_reply", {
                        "task": "补充需求", "question": "请描述你需要的调整。",
                        "agent_name": "ChatGPT", "software": "Codex", "wait_seconds": 0,
                    })
                    request_id = created.structured_content["request_id"]
                    waiting = await client.call_tool("wait_for_reply", {"request_id": request_id, "timeout_seconds": 1})
                    self.assertEqual(waiting.structured_content["status"], "pending")
                    self.assertTrue(mcp_server.store.answer_text(request_id, "先调整首页。\n保留现有导航。"))
                async with Client(mcp_server.mcp) as resumed:
                    for tool in ("get_reply", "wait_for_reply"):
                        reply = (await resumed.call_tool(tool, {"request_id": request_id})).structured_content
                        self.assertEqual(reply["request_id"], request_id)
                        self.assertEqual(reply["status"], "answered")
                        self.assertEqual(reply["reply_text"], "先调整首页。\n保留现有导航。")
            finally:
                mcp_server.store = previous

    async def test_decision_creation_waits_for_desktop_answer(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    async def answer_when_queued():
                        for _ in range(100):
                            notice = mcp_server.store.next_pending()
                            if notice is not None:
                                mcp_server.store.answer(notice.id, 1)
                                return
                            await asyncio.sleep(0.02)
                        self.fail("decision request was not queued")

                    responder = asyncio.create_task(answer_when_queued())
                    created = await client.call_tool(
                        "request_decision",
                        {"task": "同轮等待", "question": "选择继续方式", "options": [
                            {"label": "保留等待", "description": "原工具调用继续等待桌面回复。"},
                            {"label": "立即返回", "description": "只入队并交回调用方继续等待。"},
                        ]},
                    )
                    await responder
                    payload = created.structured_content
                    self.assertEqual(payload["status"], "answered")
                    self.assertEqual(payload["choice"], "立即返回")
                    self.assertEqual(payload["choice_description"], "只入队并交回调用方继续等待。")
                    self.assertEqual(payload["choice_index"], 1)
                    self.assertIn("continue this task", payload["instruction"])
                    self.assertNotIn("reply_text", payload)
            finally:
                mcp_server.store = previous

    async def test_text_reply_creation_waits_and_returns_reply_text(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    async def reply_when_queued():
                        for _ in range(100):
                            notice = mcp_server.store.next_pending()
                            if notice is not None:
                                self.assertTrue(mcp_server.store.answer_text(
                                    notice.id, "先检查首页。\n保留现有导航。"))
                                return
                            await asyncio.sleep(0.02)
                        self.fail("text reply request was not queued")

                    responder = asyncio.create_task(reply_when_queued())
                    created = await client.call_tool("request_text_reply", {
                        "task": "文字等待", "question": "请描述下一步调整。",
                    })
                    await responder
                    payload = created.structured_content
                    self.assertEqual(payload["status"], "answered")
                    self.assertEqual(payload["reply_text"], "先检查首页。\n保留现有导航。")
                    self.assertNotIn("choice", payload)
                    self.assertNotIn("choice_index", payload)
                    self.assertIn("reply_text", payload["instruction"])
            finally:
                mcp_server.store = previous

    async def test_creation_timeout_returns_pending_and_late_reply_remains_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    started = asyncio.get_running_loop().time()
                    created = await client.call_tool(
                        "request_decision",
                        {"task": "超时等待", "question": "选择稍后处理", "wait_seconds": 1, "options": [
                            {"label": "稍后继续", "description": "保留原请求，回到聊天后继续等待。"},
                            {"label": "结束请求", "description": "关闭桌面问题并结束当前等待。"},
                        ]},
                    )
                    elapsed = asyncio.get_running_loop().time() - started
                    payload = created.structured_content
                    self.assertEqual(payload["status"], "pending")
                    self.assertGreaterEqual(elapsed, 0.8)
                    self.assertLess(elapsed, 3.0)
                    self.assertIn("wait_for_reply", payload["instruction"])
                    request_id = payload["request_id"]
                    self.assertEqual(mcp_server.store.get(request_id).status, "pending")
                    mcp_server.store.answer(request_id, 0)
                    reply = await client.call_tool("get_reply", {"request_id": request_id})
                    self.assertEqual(reply.structured_content["status"], "answered")
                    self.assertEqual(reply.structured_content["choice"], "稍后继续")
            finally:
                mcp_server.store = previous

    async def test_invalid_wait_seconds_creates_no_notice(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = mcp_server.store
            mcp_server.store = NotificationStore(Path(directory) / "notifications.sqlite3")
            try:
                async with Client(mcp_server.mcp) as client:
                    for invalid in (-1, 46, True):
                        with self.subTest(wait_seconds=invalid):
                            result = await client.call_tool(
                                "request_decision",
                                {"task": "等待参数", "question": "选择一项",
                                 "wait_seconds": invalid, "options": [
                                     {"label": "方案一", "description": "允许继续当前等待与提交。"},
                                     {"label": "方案二", "description": "停止当前等待并结束请求。"},
                                 ]},
                            )
                            if isinstance(invalid, bool):
                                self.assertTrue(result.is_error, result)
                                self.assertIn("wait_seconds", result.content[0].text)
                            else:
                                self.assertFalse(result.is_error, result)
                                self.assertEqual(result.structured_content["status"], "invalid")
                                self.assertIn("wait_seconds", result.structured_content["instruction"])
                    self.assertIsNone(mcp_server.store.next_pending())
            finally:
                mcp_server.store = previous


if __name__ == "__main__":
    unittest.main()
