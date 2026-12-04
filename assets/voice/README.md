# 语音素材目录

桌宠的固定日语语音由清单驱动，音频本体和清单分离：

```text
assets/voice/
├─ README.md                 # 本说明
└─ nijika/
   ├─ README.md              # 旧普通话试听记录（仅本机）
   └─ gpt-sovits/
      ├─ README.md           # 三类台词、时长和授权说明
      └─ voice-channel.json  # 运行时读取的事件清单
```

## 公开仓库策略

本仓库是公开仓库。`assets/voice/**/*.wav` 和 `*.mp3` 属于个人使用的角色语音衍生素材，**不提交、不上传**；公开仓库只保留：

- `voice-channel.json`：事件和相对文件名；
- 各层 `README.md`：台词、时长、生成方式和授权边界；
- `tools/voice_lines_phase*.json`：可复现的台词表。

因此，从 GitHub 克隆后桌宠可以正常启动，但在补齐本地音频前不会播报语音。缺失音频会按 `VoiceChannel` 的既有逻辑静默跳过并写日志，不影响气泡、回复和任务流程。

## 本机安装语音包

1. 准备有权使用的 WAV，建议 32 kHz、单声道、16 位 PCM。
2. 按 `nijika/gpt-sovits/voice-channel.json` 中的相对路径放入 `nijika/gpt-sovits/`。
3. 启动桌宠，在设置中心“动作与陪伴”逐个试听；日志应出现 `voice_played`。
4. 构建时 `build.ps1` 只复制 `assets/voice/nijika/gpt-sovits/` 下的清单、说明和现有 WAV，不打包模型权重或训练环境。

当前本机包为 25 个事件、58 个 WAV / 58 个变体。新增同类台词时，只需增加 WAV 并在对应事件的 `variants` 中追加相对路径，不需要改 Python 触发代码。

## 授权

语音模型和角色权利与源码的 MIT 许可分开。GPT-SoVITS 模型的许可、来源和“仅个人使用、不再分发”的要求见 [第三方声明](../../THIRD_PARTY_NOTICES.md) 与 [GPT-SoVITS 语音包说明](nijika/gpt-sovits/README.md)。不要在公开 Release、网盘或仓库附件中重新分发这些 WAV。
