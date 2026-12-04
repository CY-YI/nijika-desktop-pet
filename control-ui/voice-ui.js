"use strict";

(() => {
  const form = document.getElementById("settings-form");
  if (!form || document.getElementById("voice-enabled")) return;
  const chatToggle = document.getElementById("chat-enabled")?.closest(".setting-block");
  const footer = form.querySelector(".settings-footer");
  if (!chatToggle || !footer) return;
  chatToggle.insertAdjacentHTML("afterend", [
    '<div class="setting-block setting-toggle"><div><label for="voice-enabled">虹夏语音</label>',
    '<p>任务选择、文字回复和互动时播放固定日语语音；完成提醒可点气泡右上角音符再听一次。</p></div>',
    '<input id="voice-enabled" type="checkbox" name="voice_enabled" role="switch" checked></div>',
    '<div class="setting-block"><button id="voice-preview" class="button secondary" type="button">',
    '试听当前时段问候</button><p>使用系统当前音量；关闭语音不会影响气泡和文字回复。</p></div>'
  ].join(""));
  document.getElementById("voice-preview").addEventListener("click", () => {
    window.dispatchEvent(new Event("nijika-voice-preview"));
  });
})();
