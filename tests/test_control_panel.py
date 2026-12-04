"""Meaningful isolation, conflict, image-pack and local API boundary tests."""
from __future__ import annotations

import io
import contextlib
import hashlib
import json
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

from PIL import Image, ImageDraw
from agent_setup import AgentSetup, CLIENTS, INSTALL_RULES
from control_panel import ControlApplication, ControlServer
from control_store import ControlStore, SPRITES

ROOT = Path(__file__).resolve().parents[1]


class PanelEntryTests(unittest.TestCase):
    def test_ordinary_launch_and_settings_shortcut_use_desktop_coordinator(self):
        import pet
        for arguments in ([], ["--control-panel"]):
            with patch("sys.argv", ["虹夏桌宠.exe", *arguments]), \
                    patch("pet.sprite_metrics"), patch("desktop_app.run_desktop") as launch:
                pet.main()
            self.assertEqual(launch.call_args.kwargs, {"open_settings": bool(arguments)})

    def test_desktop_entry_forwards_panel_arguments_without_starting_a_pet(self):
        import pet
        arguments = ["--serve-only", "--agent-home", str(ROOT / "diagnostics/isolated-user"), "--port", "0"]
        with patch("sys.argv", ["虹夏桌宠.exe", "--control-panel", *arguments]), \
                patch("control_panel.run_panel") as panel, patch("pet.PetWindow") as window:
            pet.main()
        panel.assert_called_once_with(arguments)
        window.assert_not_called()
        with patch("sys.argv", ["虹夏桌宠.exe", "--control-panel", "--browser"]), \
                patch("control_panel.run_panel") as panel:
            pet.main()
        panel.assert_called_once_with(["--browser"])

    def test_unknown_arguments_still_fail_for_desktop_mode(self):
        import pet
        with patch("sys.argv", ["虹夏桌宠.exe", "--unknown"]), contextlib.redirect_stderr(io.StringIO()), \
                patch("pet.PetWindow") as window:
            with self.assertRaises(SystemExit) as result:
                pet.main()
        self.assertEqual(result.exception.code, 2)
        window.assert_not_called()


def transparent_png():
    image = Image.new("RGBA", (100, 150))
    ImageDraw.Draw(image).ellipse((20, 20, 80, 130), fill="#ffc966")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class ControlStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "state/notifications.sqlite3"
        self.store = ControlStore(self.path)

    def test_settings_validate_and_preserve_unrelated_fields_across_instances(self):
        first = self.store.update_settings({"width": 380, "chat_enabled": False})
        other = ControlStore(self.path)
        second = other.update_settings({"motion": "gentle"})
        self.assertEqual(second["width"], 380)
        self.assertFalse(second["chat_enabled"])
        self.assertGreater(second["revision"], first["revision"])
        for patch in ({"width": True}, {"width": 999}, {"chat_enabled": "false"},
                      {"voice_enabled": "false"}, {"secret": "YOUR_API_KEY_HERE"}):
            with self.assertRaises(ValueError):
                self.store.update_settings(patch)
        self.assertEqual(self.store.settings(), second)

    def test_voice_preference_and_preview_request_are_local_and_validated(self):
        saved = self.store.update_settings({"voice_enabled": False})
        self.assertFalse(saved["voice_enabled"])
        with self.assertRaises(ValueError):
            self.store.request_voice_preview("../outside")
        request = self.store.request_voice_preview("daily.greeting")
        preview = json.loads((self.store.root / "voice-preview.json").read_text(encoding="utf-8"))
        self.assertEqual(preview, request)
        self.assertEqual(preview["event"], "daily.greeting")
        self.assertRegex(preview["id"], r"^[a-f0-9]{32}$")
        noon = self.store.request_voice_preview("daily.greeting.noon")
        self.assertEqual(noon["event"], "daily.greeting.noon")

    def test_static_skin_and_expression_pack_switch_with_default_recovery(self):
        png = transparent_png()
        skin = self.store.import_skin(png, "试用外观.png")
        self.assertEqual(skin["kind"], "static")
        self.store.update_settings({"skin": skin["id"]})
        self.assertEqual(len(list(self.store.skin_directory(skin["id"]).glob("*.png"))), 9)
        archive = io.BytesIO()
        with ZipFile(archive, "w") as output:
            for name in SPRITES:
                output.writestr("skin/" + name + ".png", png)
        pack = self.store.import_skin(archive.getvalue(), "表情套装.zip")
        self.assertEqual(pack["kind"], "expressions")
        self.store.update_settings({"skin": "default"})
        self.assertIsNone(self.store.skin_directory("default"))

    def test_real_antialiased_asset_without_fully_opaque_pixel_is_valid(self):
        skin = self.store.import_skin((ROOT / "assets/sprites/curious.png").read_bytes(), "默认角色副本.png")
        self.assertEqual(skin["kind"], "static")

    def test_remove_preserves_default_and_resets_only_the_active_skin(self):
        first = self.store.import_skin(transparent_png(), "第一套.png")["id"]
        second = self.store.import_skin(transparent_png(), "第二套.png")["id"]
        before = self.store.update_settings({"skin": first, "width": 260})
        self.assertFalse(self.store.remove_skin(second)["reset_to_default"])
        self.assertEqual(self.store.settings(), before)
        self.assertTrue(self.store.remove_skin(first)["reset_to_default"])
        self.assertEqual(self.store.settings(), {**before, "skin": "default", "revision": before["revision"]+1})
        self.assertEqual([item["id"] for item in self.store.skins()], ["default"])
        self.assertTrue((self.store.root / "removed-skins" / first / "manifest.json").is_file())
        self.assertFalse(self.store.remove_skin(first)["reset_to_default"])
        for invalid in ("default", "../outside", first):
            with self.assertRaises(ValueError):
                if invalid == first:
                    self.store.update_settings({"skin": first})
                else:
                    self.store.remove_skin(invalid)

    def test_skin_rejects_traversal_missing_frames_and_opaque_image(self):
        for filename in ("../curious.png", "skin/code.py", "curious.png"):
            archive = io.BytesIO()
            with ZipFile(archive, "w") as output:
                output.writestr(filename, transparent_png())
            with self.assertRaises(ValueError):
                self.store.import_skin(archive.getvalue(), "bad.zip")
        image = io.BytesIO()
        Image.new("RGB", (100, 150), "yellow").save(image, format="PNG")
        with self.assertRaises(ValueError):
            self.store.import_skin(image.getvalue(), "opaque.png")
        self.assertEqual(len(self.store.skins()), 1)

    def test_support_configuration_is_local_and_rejects_unsafe_links(self):
        self.store.update_support({"name": "测试作者", "message": "谢谢支持", "url": "https://example.com/support"})
        self.store.save_support_image(transparent_png())
        self.assertTrue(self.store.support()["has_image"])
        with self.assertRaises(ValueError):
            self.store.update_support({"name": "测试", "message": "", "url": "javascript:alert(1)"})


class AgentSetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name) / "user"
        self.home.mkdir()
        self.store = ControlStore(Path(self.temporary.name) / "state/notifications.sqlite3")
        self.setup = AgentSetup(ROOT, self.store, self.home)

    def test_codex_preview_preserves_other_config_and_backup_and_deduplicates(self):
        directory = self.home / ".codex"
        directory.mkdir()
        original = 'model = "example-model"\n[model_providers.example]\napi_key = "YOUR_API_KEY_HERE"\n'
        path = directory / "config.toml"
        path.write_text(original, encoding="utf-8")
        plan = self.setup.plan("codex", "我的助手")
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        self.assertNotIn("YOUR_API_KEY_HERE", json.dumps(plan))
        result = self.setup.apply(plan["plan_id"])
        self.assertEqual(Path(result["agent"]["backups"][0]).read_text(encoding="utf-8"), original)
        updated = path.read_text(encoding="utf-8")
        self.assertTrue(updated.startswith(original.rstrip()))
        self.assertEqual(updated.count("[mcp_servers.nijika-pet]"), 1)
        second = self.setup.plan("codex", "我的助手")
        self.setup.apply(second["plan_id"])
        self.assertEqual(len(self.store.agents()), 1)
        self.assertEqual(path.read_text(encoding="utf-8"), updated)

    def test_preview_conflict_does_not_overwrite_another_editor(self):
        plan = self.setup.plan("codex", "Codex")
        directory = self.home / ".codex"
        directory.mkdir()
        path = directory / "config.toml"
        path.write_text("# changed by another editor\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "其他程序"):
            self.setup.apply(plan["plan_id"])
        self.assertEqual(path.read_text(encoding="utf-8"), "# changed by another editor\n")
        self.assertFalse((directory / "AGENTS.md").exists())

    def test_dsh_both_profiles_preserve_existing_patch_and_repeat_without_duplicate(self):
        legacy = (
            '- insert:\n'
            '    # magpie\n'
            '    - id: magpie-mcp-nijika-pet\n'
            '      config:\n'
            '        serverName: "nijika-pet"\n'
            '        env:\n'
            '          NIJIKA_AGENT_NAME: "Claude code"\n'
        )
        for profile in ("desktop", "web"):
            path = self.home / ".dsh/profiles" / profile / "cordis.patch.yml"
            path.parent.mkdir(parents=True)
            path.write_text("# keep existing DSH patch\n" + legacy, encoding="utf-8")
        for _ in range(2):
            plan = self.setup.plan("dsh", "DSH's 助手")
            self.setup.apply(plan["plan_id"])
        for profile in ("desktop", "web"):
            value = (self.home / ".dsh/profiles" / profile / "cordis.patch.yml").read_text(encoding="utf-8")
            self.assertTrue(value.startswith("# keep existing DSH patch"))
            self.assertEqual(value.count("id: mcp-nijika-pet"), 1)
            self.assertNotIn("magpie-mcp-nijika-pet", value)
            self.assertIn("NIJIKA_AGENT_NAME: 'Agent'", value)
            self.assertIn("NIJIKA_HOST_NAME: 'DSH'", value)

    def test_custom_export_never_writes_unknown_client_and_no_arbitrary_command(self):
        plan = self.setup.plan("custom", "自定义助手", agent_identity="Claude", software="VS Code")
        self.assertFalse(plan["files"])
        self.assertFalse(plan["external_action"])
        self.assertEqual(
            plan["export"]["mcpServers"]["nijika-pet"]["command"],
            str(ROOT / "dist/虹夏MCP-v2/虹夏MCP-v2.exe"),
        )
        result = self.setup.apply(plan["plan_id"])
        self.assertEqual(result["agent"]["status"], "exported")
        self.assertFalse((self.home / ".dsh").exists())
        bundle = Path(result["agent"]["bundle_directory"])
        self.assertTrue(bundle.is_absolute())
        self.assertTrue(result["agent"]["bundle_ready"])
        config = json.loads((bundle / "nijika-mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(config, plan["export"])
        prompt = (bundle / "nijika-setup-prompt.txt").read_text(encoding="utf-8")
        self.assertEqual(prompt, result["agent"]["guide"]["prompt"])
        self.assertIn(str(bundle / "nijika-mcp.json"), prompt)
        self.assertIn(str(self.setup.mcp), prompt)
        self.assertIn('"NIJIKA_AGENT_NAME": "Claude"', prompt)
        self.assertIn('"NIJIKA_HOST_NAME": "VS Code"', prompt)
        self.assertIn("修改前备份", prompt)
        self.assertIn("目标路径未知", prompt)
        self.assertNotIn("用“下载 MCP 配置”", prompt)
        for item in result["agent"]["needed_files"]:
            self.assertTrue(Path(item["path"]).is_absolute())
            self.assertTrue(item["exists"])
        times = {path.name: path.stat().st_mtime_ns for path in bundle.iterdir()}
        self.setup.prepare_files(result["agent"])
        self.assertEqual(times, {path.name: path.stat().st_mtime_ns for path in bundle.iterdir()})

    def test_work_uses_private_staging_and_isolated_cli_home(self):
        with patch("agent_setup.shutil.which", return_value="codex.exe"):
            plan = self.setup.plan("work", "Work 助手")
        with patch("agent_setup.subprocess.run") as run:
            run.return_value.returncode = 0
            result = self.setup.apply(plan["plan_id"])
            self.assertEqual(run.call_count, 2)
            for call in run.call_args_list:
                self.assertEqual(call.kwargs["env"]["CODEX_HOME"], str(self.home / ".codex"))
                self.assertNotIn("shell", call.kwargs)
        self.assertEqual(result["agent"]["status"], "configured")
        manifest = self.store.root / "integrations/work/plugins/nijika-work-local/mcp.json"
        content = json.loads(manifest.read_text(encoding="utf-8"))
        server = content["mcpServers"]["nijika-work-pet"]
        self.assertEqual(server["args"][-1], str(self.setup.mcp))
        self.assertEqual(server["env"]["NIJIKA_AGENT_NAME"], "ChatGPT")
        self.assertEqual(server["env"]["NIJIKA_HOST_NAME"], "Work")
        work_files = result["agent"]["needed_files"]
        self.assertTrue(any(item["path"] == str(manifest) and item["exists"] for item in work_files))
        self.assertFalse(any(item["path"].endswith("AGENTS.md") for item in work_files))

    def test_each_client_prompt_has_its_real_paths_and_no_state_poll_writes(self):
        for index, client in enumerate(CLIENTS):
            with self.subTest(client=client):
                agent = {"id": f"{index:032x}", "client": client, "name": "接入验收",
                         "source_name": "接入验收", "location": str(self.setup.default_home(client))}
                info = self.setup.describe(agent)
                prompt = info["guide"]["prompt"]
                self.assertFalse(Path(info["bundle_directory"]).exists())
                for item in info["needed_files"]:
                    self.assertTrue(Path(item["path"]).is_absolute())
                    self.assertIn(item["path"], prompt)
                    self.assertEqual(item["exists"], Path(item["path"]).is_file())
                embedded = prompt.split("【完整 MCP 配置，可直接作为合并依据】\n", 1)[1].split("\n\n【请自动执行】", 1)[0]
                self.assertEqual(json.loads(embedded), info["export"])
                self.assertTrue(prompt.endswith(INSTALL_RULES))
                self.assertIn("待新会话验证", prompt)
                self.assertIn("可选项缺失不阻断 MCP", prompt)
                self.assertLess(prompt.index("【先核对 MAGPIE 与目标客户端】"), prompt.index("【请自动执行】"))
                self.assertIn("使用 MAGPIE 后跳过下方直连配置和规则写入", prompt)
                self.assertIn("NIJIKA_AGENT_NAME=auto", prompt)
                self.assertIn("Skills 中将上方列出的统一提醒技能 nijika-agent-dialog", prompt)
                self.assertIn("在 Instructions 中加入", prompt)
                self.assertIn(str(ROOT / "skills/nijika-agent-dialog/SKILL.md"), prompt)
                if client == "codex":
                    optional = {item["path"]: item for item in info["needed_files"] if not item["required"]}
                    for path in (self.home / ".codex/hooks.json", ROOT / "integrations/codex/install-hooks.ps1",
                                 ROOT / "dist/虹夏审批提醒.exe"):
                        self.assertIn(str(path), optional)
                    for event in ("UserPromptSubmit", "PermissionRequest", "PostToolUse", "Stop"):
                        self.assertIn(event, prompt)
                    self.assertIn("/hooks", prompt)
                    self.assertIn("不自动安装", prompt)
                elif client == "work":
                    self.assertIn("nijika-work-pet", prompt)
                    self.assertIn("不要将通用 nijika-pet JSON", prompt)
                    self.assertIn("尚未实现 Work 原生审批", prompt)
                elif client == "dsh":
                    self.assertIn("尚未实现 DSH 宿主原生权限", prompt)
                    self.assertIn("不要把 Codex 的钩子安装到 DSH", prompt)

    def test_codex_guide_does_not_install_or_change_optional_hooks_and_notify(self):
        directory = self.home / "custom-codex"
        directory.mkdir()
        original = ('notify = ["existing-notify.exe"]\n[mcp_servers.nijika-pet]\ncommand = ' +
                    json.dumps(str(self.setup.mcp), ensure_ascii=False) +
                    '\n[mcp_servers.nijika-pet.env]\nNIJIKA_AGENT_NAME = "原助手"\n')
        path = directory / "config.toml"
        path.write_text(original, encoding="utf-8")
        hooks = directory / "hooks.json"
        hook_bytes = b'{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"other-hook.exe"}]}]}}'
        hooks.write_bytes(hook_bytes)
        plan = self.setup.plan("codex", "新名字", str(directory))
        self.assertEqual(plan["instructions"], INSTALL_RULES)
        self.assertIn(str(hooks), plan["guide"]["prompt"])
        self.assertNotIn(str(self.home / ".codex/hooks.json"), plan["guide"]["prompt"])
        self.assertNotIn(hooks, [item["path"] for item in self.setup.plans[plan["plan_id"]]["files"]])
        result = self.setup.apply(plan["plan_id"])
        updated = path.read_text(encoding="utf-8")
        self.assertIn('NIJIKA_AGENT_NAME = "ChatGPT"', updated)
        self.assertIn('NIJIKA_HOST_NAME = "Codex"', updated)
        self.assertNotEqual(updated, original)
        self.assertEqual(hooks.read_bytes(), hook_bytes)
        self.assertEqual(result["agent"]["export"]["mcpServers"]["nijika-pet"]["env"]["NIJIKA_AGENT_NAME"], "ChatGPT")
        self.assertEqual(result["agent"]["export"]["mcpServers"]["nijika-pet"]["env"]["NIJIKA_HOST_NAME"], "Codex")

    def test_refresh_old_handoff_updates_prompt_but_leaves_client_files_untouched(self):
        agent = {"id": "f" * 32, "client": "custom", "name": "旧伙伴", "source_name": "旧伙伴",
                 "location": str(self.home), "status": "exported", "test_request_id": "keep-request"}
        self.store.save_agent(agent)
        bundle = self.setup.bundle_directory(agent["id"])
        bundle.mkdir(parents=True)
        (bundle / "nijika-setup-prompt.txt").write_text("outdated prompt", encoding="utf-8")
        (bundle / "nijika-mcp.json").write_text('{"command":"missing-old-build.exe"}', encoding="utf-8")
        protected = self.home / "unknown-client.json"
        protected.write_bytes(b'{"untouched":true}')
        ready = self.setup.prepare_files(agent)
        self.assertTrue(ready["bundle_ready"])
        self.assertEqual(json.loads((bundle / "nijika-mcp.json").read_text(encoding="utf-8")), ready["export"])
        self.assertEqual((bundle / "nijika-setup-prompt.txt").read_text(encoding="utf-8"), ready["guide"]["prompt"])
        self.assertEqual((bundle / "nijika-agent-instructions.txt").read_text(encoding="utf-8"), INSTALL_RULES)
        self.assertEqual(protected.read_bytes(), b'{"untouched":true}')
        self.assertEqual(self.store.agents()[0]["test_request_id"], "keep-request")
        times = {p.name: p.stat().st_mtime_ns for p in bundle.iterdir()}
        self.setup.prepare_files(agent)
        self.assertEqual(times, {p.name: p.stat().st_mtime_ns for p in bundle.iterdir()})


class LocalAPITests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        base = Path(self.temporary.name)
        self.app = ControlApplication(base / "state/notifications.sqlite3", ROOT, base / "user")
        self.server = ControlServer(self.app)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, path, payload=None, token=True, origin=None):
        headers = {"X-Nijika-Token": self.server.token} if token else {}
        if origin:
            headers["Origin"] = origin
        request = Request(self.server.origin + path, json.dumps(payload).encode() if payload is not None else None, headers)
        with urlopen(request, timeout=3) as response:
            return json.loads(response.read())

    def test_no_token_and_foreign_origin_rejected_valid_session_works(self):
        for token, origin in ((False,None), (True,"https://example.com"), (True,"null")):
            with self.assertRaises(HTTPError) as error:
                self.call("/api/state",token=token,origin=origin)
            self.assertEqual(error.exception.code,403)
        self.assertFalse(self.call("/api/state")["renderer"]["online"])
        with urlopen(self.server.origin, timeout=3) as response:
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
            self.assertNotIn(b"NIJIKA_SESSION_TOKEN",response.read())

    def test_discovery_is_read_only_and_old_batch_routes_cannot_write(self):
        for route in ("/api/agents/scan", "/api/agents/batch-plan", "/api/agents/batch-apply"):
            with self.subTest(route=route):
                with self.assertRaises(HTTPError) as error:
                    self.call(route, {}, token=False)
                self.assertEqual(error.exception.code, 403)
        result = self.call("/api/agents/scan", {})
        self.assertIn("gemini", [item["id"] for item in result["clients"]])
        for route in ("/api/agents/batch-plan", "/api/agents/batch-apply"):
            with self.assertRaises(HTTPError) as refused:
                self.call(route, {"clients":["gemini","copilot"], "batch_id":"retired"})
            self.assertEqual(refused.exception.code, 400)
        self.assertEqual(self.call("/api/state")["agents"], [])
        self.assertFalse(self.app.setup.home.exists())

    def test_rejected_post_bodies_return_403_without_configuring_anything(self):
        original = self.app.store.settings()
        for index in range(12):
            with self.subTest(index=index), self.assertRaises(HTTPError) as error:
                self.call("/api/settings", {"width":300}, token=index % 2 == 0,
                          origin="https://example.com" if index % 2 == 0 else None)
            self.assertEqual(error.exception.code, 403)
        self.assertEqual(self.app.store.settings(), original)
        self.assertEqual(self.app.store.agents(), [])

    def test_animation_template_import_preview_and_public_support_export(self):
        def binary(route, token=True):
            request = Request(self.server.origin + route, headers={"X-Nijika-Token": self.server.token} if token else {})
            with urlopen(request, timeout=10) as response:
                return response.read()
        for route in ("/api/skins/template", "/api/support/export"):
            with self.subTest(route=route), self.assertRaises(HTTPError) as error:
                binary(route, token=False)
            self.assertEqual(error.exception.code, 403)
        template = binary("/api/skins/template")
        skin = self.app.store.import_skin(template, "template.zip")
        self.assertEqual(skin["kind"], "animated")
        with Image.open(io.BytesIO(binary("/skin/" + skin["id"] + "/idle.webp"))) as image:
            self.assertTrue(image.is_animated)
        self.app.store.update_support({"name": "Test author", "message": "Thank you", "url": "https://example.com/support"})
        with ZipFile(io.BytesIO(binary("/api/support/export"))) as archive:
            names = archive.namelist()
            self.assertIn("distribution/support.json", names)
            self.assertEqual(set(names) - {"distribution/support.json", "distribution/support.png"}, set())
            config = json.loads(archive.read("distribution/support.json"))
            self.assertEqual(config["name"], "Test author")
            if "distribution/support.png" in names:
                self.assertEqual(config["image_sha256"],
                                 hashlib.sha256(archive.read("distribution/support.png")).hexdigest())
        self.assertTrue(all("capabilities" in client for client in self.call("/api/state")["clients"]))

    def test_page_loads_draft_controller_before_app_and_serves_its_real_source(self):
        with urlopen(self.server.origin, timeout=3) as response:
            html = response.read().decode("utf-8")
        self.assertLess(html.index('src="/form-state.js"'), html.index('src="/app.js"'))
        with urlopen(self.server.origin + "/form-state.js", timeout=3) as response:
            self.assertEqual(response.headers.get_content_type(), "text/javascript")
            self.assertEqual(response.read(), (ROOT / "control-ui/form-state.js").read_bytes())
        with urlopen(self.server.origin + "/voice-ui.js", timeout=3) as response:
            self.assertEqual(response.headers.get_content_type(), "text/javascript")
            self.assertEqual(response.read(), (ROOT / "control-ui/voice-ui.js").read_bytes())

    def test_voice_preview_requires_a_live_pet_and_writes_only_an_event_request(self):
        with self.assertRaises(HTTPError) as offline:
            self.call("/api/voice/preview", {"event": "daily.greeting"})
        self.assertEqual(offline.exception.code, 400)
        (self.app.store.root / "renderer-status.json").write_text(json.dumps({
            "heartbeat_at": time.time(), "window_visible": True,
            "supports_control": True, "applied_revision": 0,
        }), encoding="utf-8")
        result = self.call("/api/voice/preview", {"event": "daily.greeting"})
        self.assertEqual(result["status"], "queued")
        preview = json.loads((self.app.store.root / "voice-preview.json").read_text(encoding="utf-8"))
        self.assertEqual(preview["event"], "daily.greeting")
        with self.assertRaises(HTTPError) as invalid:
            self.call("/api/voice/preview", {"event": "task.choice"})
        self.assertEqual(invalid.exception.code, 400)

    def test_notice_visibility_tracks_the_bubble_instead_of_the_pet_body(self):
        request = self.app.notifications.create("Codex", "下一步", "先做哪项？", ["继续"])
        status = self.app.store.root / "renderer-status.json"
        status.write_text(json.dumps({
            "heartbeat_at": time.time(), "window_visible": True,
            "bubble_visible": False, "active_notice_id": request.id,
        }), encoding="utf-8")
        self.assertFalse(self.call("/api/notices/" + request.id)["visible"])
        status.write_text(json.dumps({
            "heartbeat_at": time.time(), "window_visible": True,
            "bubble_visible": True, "active_notice_id": request.id,
        }), encoding="utf-8")
        self.assertTrue(self.call("/api/notices/" + request.id)["visible"])

    def test_start_restores_a_hidden_pet_without_spawning_another_process(self):
        status = self.app.store.root / "renderer-status.json"
        status.write_text(json.dumps({
            "heartbeat_at": time.time(), "window_visible": False,
        }), encoding="utf-8")
        with patch("control_panel.show_pet_window", return_value=True) as restore, \
                patch("control_panel.subprocess.Popen") as spawn:
            result = self.call("/api/pet/start", {})
        self.assertFalse(result["started"])
        self.assertTrue(result["restored"])
        self.assertIn("回到桌面", result["message"])
        restore.assert_called_once_with()
        spawn.assert_not_called()

    def test_start_does_not_duplicate_an_already_visible_pet(self):
        status = self.app.store.root / "renderer-status.json"
        status.write_text(json.dumps({
            "heartbeat_at": time.time(), "window_visible": True,
        }), encoding="utf-8")
        with patch("control_panel.show_pet_window") as restore, \
                patch("control_panel.subprocess.Popen") as spawn:
            result = self.call("/api/pet/start", {})
        self.assertFalse(result["started"])
        self.assertFalse(result["restored"])
        self.assertIn("已经在桌面运行", result["message"])
        restore.assert_not_called()
        spawn.assert_not_called()

    def test_same_pending_test_reused_click_readback_is_not_external_agent_verification(self):
        library = self.app.setup.home / ".config/magpie/library.json"
        library.parent.mkdir(parents=True)
        library.write_text(json.dumps({"mcp":[{"name":"nijika-pet", "command":str(self.app.setup.mcp),
                                               "agents":["obsidian"]}]}), encoding="utf-8")
        plan = self.call("/api/agents/plan", {"client":"custom","name":"本机测试",
                                            "agent_identity":"ChatGPT","software":"Obsidian"})
        result = self.call("/api/agents/apply", {"plan_id":plan["plan_id"]})
        self.assertEqual(result["agent"]["guide"]["title"], "核对已分发的 MAGPIE 连接")
        self.assertIn("不授权修改客户端配置", result["agent"]["guide"]["prompt"])
        files = result["agent"]["needed_files"]
        self.assertTrue(any(
            str(ROOT / "dist/虹夏MCP-v2/虹夏MCP-v2.exe") == item["path"] for item in files))
        self.assertTrue(all("label" in item and "exists" in item for item in files))
        first = self.call("/api/agents/test", {"id":result["agent"]["id"]})
        second = self.call("/api/agents/test", {"id":result["agent"]["id"]})
        self.assertEqual(first["request_id"],second["request_id"])
        notice = self.app.notifications.get(first["request_id"])
        self.assertEqual((notice.agent, notice.software), ("ChatGPT", "Obsidian"))
        self.assertNotIn("export", result["agent"])
        self.assertFalse(first["visible"])
        self.app.notifications.answer(first["request_id"],0)
        reply = self.call("/api/notices/" + first["request_id"])
        self.assertEqual(reply["choice"],"收到测试")
        agent = self.call("/api/state")["agents"][0]
        self.assertEqual(agent["guide"]["title"], "核对已分发的 MAGPIE 连接")
        self.assertEqual(len(agent["guide"]["steps"]), 3)
        self.assertTrue(len(agent["needed_files"]) >= 3)
        self.assertEqual(reply["status"],"answered")
        self.assertEqual(self.call("/api/state")["agents"][0]["status"],"managed")

    def test_old_profile_prepare_creates_no_direct_bundle(self):
        agent = {"id": "a" * 32, "client": "custom", "name": "旧伙伴", "source_name": "旧伙伴",
                 "location": str(self.app.setup.home), "status": "exported", "test_request_id": None}
        self.app.store.save_agent(agent)
        state = self.call("/api/state")
        old = state["agents"][0]
        bundle = self.app.setup.bundle_directory(agent["id"])
        self.assertNotIn("export", old)
        self.assertFalse(bundle.exists())
        with self.assertRaises(HTTPError) as denied:
            self.call("/api/agents/prepare", {"id": agent["id"]}, token=False)
        self.assertEqual(denied.exception.code, 403)
        ready = self.call("/api/agents/prepare", {"id": agent["id"]})["agent"]
        self.assertIn("通过 MAGPIE", ready["guide"]["title"])
        self.assertTrue(all(item["exists"] for item in ready["needed_files"]))
        self.assertFalse(bundle.exists())
        with self.assertRaises(HTTPError) as missing:
            self.call("/api/agents/prepare", {"id": "unknown"})
        self.assertEqual(missing.exception.code, 400)

    def test_magpie_handoff_without_dsh_profiles_then_register_existing_distribution(self):
        setup = self.app.setup
        payload = {"client": "dsh", "name": "DSH", "via_magpie": False}
        guide = self.call("/api/agents/plan", payload)
        self.assertTrue(guide["handoff"])
        self.assertNotIn("plan_id", guide)
        self.assertFalse(guide["files"])
        self.assertNotIn("export", guide)
        self.assertFalse(self.app.store.agents())
        self.assertTrue(guide["guide"]["prompt"].startswith("本次请通过本机 MAGPIE"))
        self.assertIn(str(setup.mcp), guide["guide"]["prompt"])
        self.assertIn("统一提醒技能 nijika-agent-dialog", guide["guide"]["prompt"])
        self.assertIn("在 Instructions 中加入", guide["guide"]["prompt"])
        self.assertNotIn("【完整 MCP 配置", guide["guide"]["prompt"])
        library = setup.home / ".config/magpie/library.json"
        library.parent.mkdir(parents=True)
        contents = json.dumps({"mcp": [{"name": "nijika-pet", "command": str(setup.mcp), "agents": ["dsh"]}]})
        library.write_text(contents, encoding="utf-8")
        managed = self.call("/api/agents/plan", payload)
        self.assertEqual(managed["manager"], "magpie")
        self.assertFalse(managed["files"])
        saved = self.call("/api/agents/apply", {"plan_id": managed["plan_id"]})["agent"]
        self.assertEqual(saved["status"], "managed")
        self.assertIn("本次不授权修改", saved["guide"]["prompt"])
        self.assertFalse(setup.bundle_directory(saved["id"]).exists())
        self.assertFalse((setup.home / ".dsh").exists())
        self.assertEqual(library.read_text(encoding="utf-8"), contents)

    def test_configured_guide_is_verification_and_rechecks_magpie_ownership(self):
        setup = self.app.setup
        plan = setup.plan("gemini", "Gemini")
        with self.assertRaises(HTTPError) as legacy:
            self.call("/api/agents/apply", {"plan_id": plan["plan_id"]})
        self.assertEqual(legacy.exception.code, 400)
        config = setup.home / ".gemini/settings.json"
        self.assertFalse(config.exists())
        # Create an isolated old installation to exercise the migration UI.
        agent = setup.apply(plan["plan_id"])["agent"]
        migration = self.call("/api/agents/prepare", {"id": agent["id"]})["agent"]
        self.assertIn("通过 MAGPIE", migration["guide"]["title"])
        self.assertNotIn("【请自动执行】", migration["guide"]["prompt"])
        previous = config.read_bytes()
        library = setup.home / ".config/magpie/library.json"
        library.parent.mkdir(parents=True)
        library.write_text(json.dumps({"mcp": [{"name": "nijika-pet", "command": str(setup.mcp),
                                                "agents": ["gemini"]}]}), encoding="utf-8")
        reread = self.call("/api/agents/prepare", {"id": agent["id"]})["agent"]
        self.assertEqual(reread["manager"], "magpie")
        self.assertNotIn("export", reread)
        self.assertNotIn("【请自动执行】", reread["guide"]["prompt"])
        self.assertEqual(config.read_bytes(), previous)
        current = self.call("/api/state")["agents"][0]
        self.assertEqual((current["manager"], current["status"]), ("magpie", "managed"))
        self.assertEqual(self.app.store.agent(agent["id"])["status"], "configured")
        self.assertFalse(any(item["path"].endswith("nijika-mcp.json") for item in reread["needed_files"]))
        with self.assertRaises(HTTPError) as denied:
            self.call("/api/agents/export/" + agent["id"])
        self.assertEqual(denied.exception.code, 400)

    def test_focus_reminder_and_note_endpoints_drive_the_companion_snapshot(self):
        started = self.call("/api/focus",{"action":"start"})
        self.assertEqual(started["status"],"running")
        self.assertGreater(started["remaining_seconds"],0)
        configured = self.call("/api/focus",{"action":"configure","focus_minutes":30,"break_minutes":10})
        self.assertEqual((configured["focus_minutes"],configured["break_minutes"]),(30,10))
        with self.assertRaises(HTTPError):
            self.call("/api/focus",{"action":"configure","focus_minutes":999,"break_minutes":10})
        with self.assertRaises(HTTPError):
            self.call("/api/focus",{"action":"explode"})

        reminders = self.call("/api/reminders",{"enabled":True,"sedentary_minutes":70,"water_minutes":30,"eye_minutes":20})
        self.assertEqual(reminders["sedentary_minutes"],70)
        paused = self.call("/api/reminders",{"pause_minutes":30})
        self.assertGreater(paused["paused_until"],time.time())
        with self.assertRaises(HTTPError):
            self.call("/api/reminders",{"water_minutes":3})

        note = self.call("/api/notes",{"action":"add","text":"  写周报  "})
        self.assertEqual(note["text"],"写周报")
        self.assertTrue(self.call("/api/notes",{"action":"toggle","id":note["id"]})["done"])
        with self.assertRaises(HTTPError):
            self.call("/api/notes",{"action":"add","text":""})
        self.assertTrue(self.call("/api/notes",{"action":"remove","id":note["id"]})["removed"])

        snapshot = self.call("/api/state")["companion"]
        self.assertEqual({"pomodoro","reminders","notes","affection"},set(snapshot))
        self.assertEqual(snapshot["notes"],[])
        self.assertGreaterEqual(snapshot["affection"]["points"],1)


if __name__ == "__main__":
    unittest.main()
