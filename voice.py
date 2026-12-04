"""Fixed Japanese voice channels for desktop events.

The manifest is intentionally data-only: adding another take or a new event
does not require changing the win32 message loop.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable


EVENT_NAME = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
MAX_VARIANTS = 8


class WindowsVoicePlayer:
    """Play one WAV at a time without blocking the desktop message loop."""

    def __init__(self, logger: Callable[[str, str], None] | None = None):
        self._logger = logger or (lambda _event, _detail: None)

    def play(self, path: Path) -> bool:
        try:
            import winsound

            winsound.PlaySound(
                str(path),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
            return True
        except (OSError, RuntimeError, ValueError) as error:
            self._logger("voice_play_failed", f"{path.name}: {error!r}")
            return False

    def stop(self) -> None:
        try:
            import winsound

            winsound.PlaySound(None, 0)
        except (OSError, RuntimeError, ValueError):
            pass


class VoiceChannel:
    """Resolve event names to fixed WAV files and rotate takes per event."""

    def __init__(self, root: Path, manifest_name: str = "voice-channel.json",
                 player: object | None = None,
                 logger: Callable[[str, str], None] | None = None):
        self.root = Path(root).resolve()
        self.manifest_path = self.root / manifest_name
        self._logger = logger or (lambda _event, _detail: None)
        self.player = player or WindowsVoicePlayer(self._logger)
        self.events: dict[str, tuple[Path, ...]] = {}
        self._cursor: dict[str, int] = {}
        self.error = ""
        self._load()

    def _load(self) -> None:
        try:
            document = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if not isinstance(document, dict) or document.get("version") != 1:
                raise ValueError("voice manifest version must be 1")
            raw_events = document.get("events")
            if not isinstance(raw_events, dict):
                raise ValueError("voice manifest events must be an object")
            events: dict[str, tuple[Path, ...]] = {}
            for event, specification in raw_events.items():
                if not isinstance(event, str) or not EVENT_NAME.fullmatch(event):
                    raise ValueError(f"invalid voice event name: {event!r}")
                if not isinstance(specification, dict):
                    raise ValueError(f"voice event {event} must be an object")
                variants = specification.get("variants")
                if (not isinstance(variants, list) or not 1 <= len(variants) <= MAX_VARIANTS
                        or any(not isinstance(item, str) or not item for item in variants)):
                    raise ValueError(f"voice event {event} needs 1–{MAX_VARIANTS} variants")
                resolved: list[Path] = []
                for item in variants:
                    relative = Path(item)
                    if relative.is_absolute() or relative.suffix.lower() != ".wav":
                        raise ValueError(f"voice variant must be a relative WAV: {item}")
                    candidate = (self.root / relative).resolve()
                    try:
                        candidate.relative_to(self.root)
                    except ValueError as error:
                        raise ValueError(f"voice variant escapes the voice pack: {item}") from error
                    resolved.append(candidate)
                events[event] = tuple(resolved)
            self.events = events
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as error:
            self.error = str(error)
            self._logger("voice_manifest_failed", f"{self.manifest_path}: {error!r}")

    def has_event(self, event: str) -> bool:
        return event in self.events

    def _next_path(self, event: str) -> Path | None:
        variants = self.events.get(event)
        if not variants:
            return None
        start = self._cursor.get(event, 0) % len(variants)
        for offset in range(len(variants)):
            index = (start + offset) % len(variants)
            path = variants[index]
            if path.is_file():
                self._cursor[event] = (index + 1) % len(variants)
                return path
        self._logger("voice_variants_missing", event)
        return None

    def play(self, event: str) -> bool:
        path = self._next_path(event)
        if path is None:
            return False
        try:
            played = bool(self.player.play(path))
        except (OSError, RuntimeError, ValueError) as error:
            self._logger("voice_play_failed", f"{event}: {error!r}")
            return False
        if played:
            self._logger("voice_played", f"{event} file={path.name}")
        return played

    def stop(self) -> None:
        try:
            self.player.stop()
        except (OSError, RuntimeError, ValueError):
            pass


def notice_voice_event(kind: str, choices: tuple[str, ...],
                       descriptions: tuple[str, ...], accepts_text: bool) -> str | None:
    """Only requests that wait for a user answer are auto-announced."""
    if kind != "agent":
        return None
    if len(choices) >= 2 and len(descriptions) == len(choices) and all(descriptions):
        return "task.choice"
    if not choices and accepts_text:
        return "task.text_reply"
    return None


def is_completion_notice(kind: str, choices: tuple[str, ...]) -> bool:
    return kind == "agent" and choices == ("知道了",)


def bundled_voice_directory() -> Path:
    import sys

    return (Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
            / "assets" / "voice" / "nijika" / "gpt-sovits")
