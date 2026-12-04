"""Fixed voice channels, one-shot announcements and manual completion replay."""
from __future__ import annotations

import json
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from notification_store import NotificationStore
from pet import BubbleNotice, PetWindow, bubble_voice_rect, render_bubble
from voice import VoiceChannel, is_completion_notice, notice_voice_event


ROOT = Path(__file__).resolve().parents[1]
VOICE_ROOT = ROOT / "assets/voice/nijika/gpt-sovits"


def write_wav(path: Path, *, seconds: float = 0.05) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(32000)
        output.writeframes(b"\0\0" * int(32000 * seconds))


class FakePlayer:
    def __init__(self):
        self.played: list[Path] = []
        self.stopped = 0

    def play(self, path: Path) -> bool:
        self.played.append(path)
        return True

    def stop(self) -> None:
        self.stopped += 1


class FakeVoice:
    def __init__(self):
        self.played: list[str] = []
        self.stopped = 0

    def has_event(self, event: str) -> bool:
        return False

    def play(self, event: str) -> bool:
        self.played.append(event)
        return True

    def stop(self) -> None:
        self.stopped += 1


class FakeVoiceWithEvents(FakeVoice):
    def __init__(self, events):
        super().__init__()
        self.events = set(events)

    def has_event(self, event: str) -> bool:
        return event in self.events


class VoiceChannelTests(unittest.TestCase):
    def notebook(self, events: dict) -> tuple[tempfile.TemporaryDirectory, Path]:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "voice-channel.json").write_text(json.dumps({"version": 1, "events": events}), encoding="utf-8")
        return temporary, root

    def test_channel_rotates_variants_and_skips_missing_files(self):
        _, root = self.notebook({
            "interaction.pet": {"variants": ["missing.wav", "one.wav", "two.wav"]},
            "task.choice": {"variants": ["one.wav"]},
        })
        write_wav(root / "one.wav")
        write_wav(root / "two.wav")
        player = FakePlayer()
        channel = VoiceChannel(root, player=player)
        self.assertTrue(channel.play("interaction.pet"))
        self.assertTrue(channel.play("interaction.pet"))
        self.assertEqual([path.name for path in player.played], ["one.wav", "two.wav"])
        self.assertTrue(channel.play("interaction.pet"))
        self.assertEqual(player.played[-1].name, "one.wav")

    def test_missing_event_or_manifest_path_escape_is_silent(self):
        _, root = self.notebook({
            "interaction.pet": {"variants": ["missing.wav"]},
            "bad.path": {"variants": ["../outside.wav"]},
        })
        player = FakePlayer()
        channel = VoiceChannel(root, player=player)
        self.assertFalse(channel.play("interaction.pet"))
        self.assertFalse(channel.play("unknown.event"))
        self.assertTrue(channel.error)
        self.assertEqual(player.played, [])

    @unittest.skipUnless(any(VOICE_ROOT.rglob("*.wav")), "local voice pack not installed")
    def test_bundled_manifest_resolves_to_real_pcm_wav_files(self):
        player = FakePlayer()
        channel = VoiceChannel(VOICE_ROOT, player=player)
        self.assertEqual(channel.error, "")
        self.assertIn("task.choice", channel.events)
        self.assertIn("interaction.focus_done", channel.events)
        for event, variants in channel.events.items():
            for path in variants:
                self.assertTrue(path.is_file(), f"{event}: {path}")
                with path.open("rb") as source:
                    header = source.read(12)
                self.assertEqual(header[:4], b"RIFF", path.name)
                self.assertEqual(header[8:12], b"WAVE", path.name)

    def test_bundled_manifest_declares_phase3_voice_pack(self):
        manifest = json.loads((VOICE_ROOT / "voice-channel.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], 1)
        self.assertEqual(len(manifest["events"]), 25)
        self.assertEqual(sum(len(item["variants"]) for item in manifest["events"].values()), 58)

    def test_notification_classification_only_waits_for_real_answers(self):
        self.assertEqual(notice_voice_event(
            "agent", ("先做界面", "先做服务"), ("先确认交互。", "先验证连接。"), True), "task.choice")
        self.assertEqual(notice_voice_event("agent", (), (), True), "task.text_reply")
        self.assertIsNone(notice_voice_event("agent", ("知道了",), ("",), True))
        self.assertIsNone(notice_voice_event("approval", ("知道了",), ("",), True))
        self.assertIsNone(notice_voice_event("text_demo", (), (), True))
        self.assertTrue(is_completion_notice("agent", ("知道了",)))
        self.assertFalse(is_completion_notice("approval", ("知道了",)))


class VoiceClaimTests(unittest.TestCase):
    def test_claim_is_atomic_and_persists_across_store_instances(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notifications.sqlite3"
            store = NotificationStore(path)
            notice = store.create("Codex", "下一步", "先做哪项？", [
                {"label": "先做界面", "description": "先确认交互。", "recommended": True},
                {"label": "先做服务", "description": "先验证连接。"},
            ], software="Codex")
            self.assertTrue(store.claim_voice_event(notice.id, "task.choice"))
            self.assertFalse(store.claim_voice_event(notice.id, "task.choice"))
            reopened = NotificationStore(path)
            self.assertFalse(reopened.claim_voice_event(notice.id, "task.choice"))


def voice_window(store: NotificationStore) -> PetWindow:
    window = object.__new__(PetWindow)
    window.notifications = store
    window.voice_channel = FakeVoice()
    window.voice_enabled = True
    window.announced_voice_ids = set()
    window.next_notice_poll = 0
    window.defer_next_notice_until = 0
    window.last_notice_show_log_at = 0
    window.last_logged_notice_id = None
    window.last_notice_error_at = 0
    window.active_notice_id = None
    window.x = window.y = 0
    window.width, window.height = 320, 480
    window.bubble = SimpleNamespace(
        notice=None, hwnd=123, reply_drafts={},
        show=Mock(side_effect=lambda notice, anchor: setattr(window.bubble, "notice", notice)),
        hide=Mock(side_effect=lambda: setattr(window.bubble, "notice", None)),
        ensure_display=Mock(return_value=False),
    )
    window.set_state = Mock()
    window.stop_interaction = Mock()
    return window


class PetVoiceRoutingTests(unittest.TestCase):
    def test_choice_autoplays_once_even_when_bubble_is_redrawn(self):
        with tempfile.TemporaryDirectory() as directory:
            store = NotificationStore(Path(directory) / "notifications.sqlite3")
            notice = store.create("Codex", "下一步", "先做哪项？", [
                {"label": "先做界面", "description": "先确认交互。", "recommended": True},
                {"label": "先做服务", "description": "先验证连接。"},
            ], software="Codex")
            window = voice_window(store)
            with patch("pet.log_notice_event"):
                window._poll_notifications(1.0)
                self.assertEqual(window.voice_channel.played, ["task.choice"])
                window.next_notice_poll = 0
                window._poll_notifications(2.0)
            self.assertEqual(window.voice_channel.played, ["task.choice"])
            self.assertEqual(window.bubble.notice.request_id, notice.id)

    def test_text_reply_autoplays_but_completion_waits_for_music_button(self):
        with tempfile.TemporaryDirectory() as directory:
            store = NotificationStore(Path(directory) / "notifications.sqlite3")
            text = store.create("Codex", "请回复", "结果要怎么处理？", (), software="Codex", accepts_text=True)
            window = voice_window(store)
            with patch("pet.log_notice_event"):
                window._poll_notifications(1.0)
            self.assertEqual(window.voice_channel.played, ["task.text_reply"])
            store.dismiss(text.id)
            completion = store.create("Codex", "任务完成", "已整理完成。", ("知道了",),
                                      software="Codex", accepts_text=True)
            window.bubble.notice = None
            window.next_notice_poll = 0
            with patch("pet.log_notice_event"):
                window._poll_notifications(3.0)
            self.assertEqual(window.voice_channel.played, ["task.text_reply"])
            self.assertEqual(window.bubble.notice.voice_event, "task.complete")
            window._bubble_voice(window.bubble.notice)
            self.assertEqual(window.voice_channel.played, ["task.text_reply", "task.complete"])
            self.assertEqual(store.get(completion.id).status, "pending")

    def test_approval_and_muted_requests_never_autoplay(self):
        with tempfile.TemporaryDirectory() as directory:
            store = NotificationStore(Path(directory) / "notifications.sqlite3")
            approval = store.create("Codex", "命令需要授权", "请在 Codex 授权", ("知道了",),
                                    kind="approval", software="Codex")
            window = voice_window(store)
            window.voice_enabled = False
            decision = store.create("Codex", "下一步", "先做哪项？", [
                {"label": "先做界面", "description": "先确认交互。"},
                {"label": "先做服务", "description": "先验证连接。"},
            ], software="Codex")
            with patch("pet.log_notice_event"):
                window._poll_notifications(1.0)
            self.assertEqual(window.voice_channel.played, [])
            self.assertEqual(window.bubble.notice.voice_event, "")
            self.assertEqual(store.get(approval.id).status, "pending")
            store.dismiss(approval.id)
            window.bubble.notice = None
            window.next_notice_poll = 0
            with patch.object(store, "next_pending", return_value=store.get(decision.id)), \
                    patch("pet.log_notice_event"):
                window._poll_notifications(2.0)
            self.assertEqual(window.voice_channel.played, [])
            window.voice_enabled = True
            window.bubble.notice = None
            window.next_notice_poll = 0
            with patch.object(store, "next_pending", return_value=store.get(decision.id)), \
                    patch("pet.log_notice_event"):
                window._poll_notifications(3.0)
            self.assertEqual(window.voice_channel.played, [])
            self.assertEqual(store.get(decision.id).status, "pending")

    def test_muted_completion_keeps_manual_music_button(self):
        with tempfile.TemporaryDirectory() as directory:
            store = NotificationStore(Path(directory) / "notifications.sqlite3")
            completion = store.create("Codex", "任务完成", "已整理完成。", ("知道了",),
                                      software="Codex", accepts_text=True)
            window = voice_window(store)
            window.voice_enabled = False
            with patch("pet.log_notice_event"):
                window._poll_notifications(1.0)
            self.assertEqual(window.voice_channel.played, [])
            self.assertEqual(window.bubble.notice.voice_event, "task.complete")
            window._bubble_voice(window.bubble.notice)
            self.assertEqual(window.voice_channel.played, ["task.complete"])

    def test_interaction_and_daily_greeting_use_fixed_channels(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            window = object.__new__(PetWindow)
            window.voice_channel = FakeVoice()
            window.voice_enabled = True
            window.voice_state_path = root / "voice-state.json"
            window.daily_greeting_pending = True
            window.active_notice_id = None
            window.bubble = SimpleNamespace(notice=None)
            window.interaction_snapshot = {"enabled": True, "touch_enabled": True}
            window.active_notice_id = None
            window.interaction_action = None
            window.interaction_started = 0.0
            window.interaction_duration = 0.0
            window.bounce_started = 0.0
            window.next_health_write = 0.0
            window.tick = Mock()
            window._maybe_daily_greeting()
            self.assertEqual(window.voice_channel.played, ["daily.greeting"])
            self.assertFalse(window.daily_greeting_pending)
            self.assertTrue(window.voice_state_path.is_file())
            window.start_interaction("pet")
            self.assertEqual(window.voice_channel.played, ["daily.greeting", "interaction.pet"])

    def test_greeting_event_follows_time_of_day_with_fallback(self):
        window = object.__new__(PetWindow)
        window.voice_channel = FakeVoiceWithEvents({
            "daily.greeting", "daily.greeting.morning", "daily.greeting.noon",
            "daily.greeting.evening", "daily.greeting.night",
        })
        self.assertEqual(window._greeting_event(8), "daily.greeting.morning")
        self.assertEqual(window._greeting_event(12), "daily.greeting.noon")
        self.assertEqual(window._greeting_event(19), "daily.greeting.evening")
        self.assertEqual(window._greeting_event(23), "daily.greeting.night")
        self.assertEqual(window._greeting_event(3), "daily.greeting.night")
        window.voice_channel = FakeVoiceWithEvents({"daily.greeting"})
        self.assertEqual(window._greeting_event(8), "daily.greeting")

    def test_focus_start_and_break_done_use_their_channels(self):
        window = object.__new__(PetWindow)
        window.companion = SimpleNamespace(
            pomodoro=Mock(return_value={"status": "idle"}),
            pomodoro_action=Mock(return_value={"status": "running", "focus_minutes": 25}),
            take_event=Mock(return_value="break_done"),
            due_reminder=Mock(return_value=None),
        )
        window.voice_channel = FakeVoice()
        window.voice_enabled = True
        window.badge_cache = None
        window.next_companion_poll = 0.0
        window.active_notice_id = None
        window.bubble = SimpleNamespace(notice=None, show=Mock())
        window._focus_badge = Mock(return_value=None)
        window._bubble_anchor = Mock(return_value=(0, 0))
        window.start_bounce = Mock()
        window.set_state = Mock()
        window.say = Mock()
        with patch("pet.log_notice_event"):
            window.toggle_focus()
            window._poll_companion(10.0)
        self.assertEqual(window.voice_channel.played, ["focus.start", "focus.break_done"])

    def test_every_interaction_action_has_a_voice_event(self):
        from interaction_motion import ACTIONS
        from pet import INTERACTION_VOICE_EVENTS

        self.assertEqual(set(INTERACTION_VOICE_EVENTS), set(ACTIONS))

    def test_focus_pause_and_resume_use_their_channels(self):
        window = object.__new__(PetWindow)
        timer = {"status": "running"}

        def pomodoro():
            return dict(timer)

        def pomodoro_action(action):
            timer["status"] = "paused" if action == "pause" else "running"
            return {"status": timer["status"], "focus_minutes": 25}

        window.companion = SimpleNamespace(
            pomodoro=pomodoro,
            pomodoro_action=pomodoro_action,
        )
        window.voice_channel = FakeVoice()
        window.voice_enabled = True
        window.badge_cache = None
        window.bubble = SimpleNamespace(notice=None, show=Mock())
        window._focus_badge = Mock(return_value=None)
        window._bubble_anchor = Mock(return_value=(0, 0))
        window.start_bounce = Mock()
        window.say = Mock()
        with patch("pet.log_notice_event"):
            window.toggle_focus()
            window.toggle_focus()
        self.assertEqual(window.voice_channel.played, ["focus.pause", "focus.resume"])

    def test_affection_stage_up_uses_level_up_channel(self):
        window = object.__new__(PetWindow)
        window.companion = SimpleNamespace(
            take_event=Mock(return_value=None),
            pomodoro=Mock(return_value={"status": "idle"}),
            due_reminder=Mock(return_value=None),
            affection=Mock(return_value={"stage": {"index": 1}}),
        )
        window.last_affection_stage = 0
        window.voice_channel = FakeVoice()
        window.voice_enabled = True
        window.badge_cache = None
        window.next_companion_poll = 0.0
        window.active_notice_id = None
        window.bubble = SimpleNamespace(notice=None, show=Mock())
        window._focus_badge = Mock(return_value=None)
        window._bubble_anchor = Mock(return_value=(0, 0))
        window.set_state = Mock()
        with patch("pet.log_notice_event"):
            window._poll_companion(10.0)
        self.assertEqual(window.voice_channel.played, ["companion.level_up"])
        self.assertEqual(window.last_affection_stage, 1)

    def test_completion_music_icon_stays_inside_bubble_and_clear_of_close(self):
        notice = BubbleNotice("Codex · 任务完成", "已整理完成。", actions=("知道了",),
                              kind="agent", request_id="a" * 32, source="ChatGPT · Codex",
                              accepts_text=True, voice_event="task.complete")
        image, actions, close_rect, edit = render_bubble(notice)
        self.assertIsNone(edit)
        self.assertEqual(len(actions), 2)
        voice_rect = bubble_voice_rect(image.width)
        self.assertLess(voice_rect[2], close_rect[0])
        self.assertGreaterEqual(voice_rect[0], 0)
        self.assertLess(voice_rect[3], image.height)
        icon = image.crop(voice_rect)
        pixels = icon.load()
        ink_pixels = sum(1 for x in range(icon.width) for y in range(icon.height)
                         if (pixel := pixels[x, y])[3]
                         and pixel[0] < 190 and pixel[1] < 145 and pixel[2] < 105)
        self.assertGreater(ink_pixels, 40)


if __name__ == "__main__":
    unittest.main()
