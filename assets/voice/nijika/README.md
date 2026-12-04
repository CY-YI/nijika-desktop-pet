# 虹夏桌宠试听语音

> 公开仓库只保留本说明和语音清单；本目录及子目录的 WAV/MP3 是个人使用的角色语音衍生素材，已由 `.gitignore` 排除，不上传 GitHub。公开克隆需要自行准备有权使用的音频。授权边界见 [第三方声明](../../../THIRD_PARTY_NOTICES.md)。

桌宠要用的四条日语提示音见 [GPT-SoVITS 日语语音包](gpt-sovits/README.md)。

## 早期普通话试听

这是一组供桌宠试听的普通话台词。音色明亮、偏高，四条场景台词共用一段合成参考音频。

| 文件 | 用途 | 台词 |
| --- | --- | --- |
| `greeting.wav` | 开场问候 | 早上好呀！今天也要一起加油哦。 |
| `task-complete.wav` | 任务完成 | 好啦，任务完成了！有空就来看看结果吧。 |
| `ask-choice.wav` | 等待选择 | 有个小问题想听听你的意见，你想选哪一个呢？ |
| `take-a-break.wav` | 休息提醒 | 辛苦啦！先放下手头的事，起来喝口水吧。 |
| `voice-reference.wav` | 合成参考音频 | 大家好呀，我是虹夏！今天也要元气满满地一起加油哦。遇到麻烦的话，就先深呼吸一下，然后我们一件一件慢慢来，好不好？ |
| `preview-online.wav` | 初次音色试听 | 早上好呀，今天也要一起加油哦！ |

参考音频和初次试听使用 [OmniVoice 的声音设计演示](https://huggingface.co/spaces/k2-fsa/OmniVoice) 生成，选用青年女声和高音调。四条场景台词用 [VoiceStudio v0.5.8 的 OmniVoice GGUF 引擎](https://github.com/debpalash/VoiceStudio/blob/v0.5.8/docs/engines/omnivoice-gguf.md) 在本机生成，采用 [Q8_0 权重](https://huggingface.co/Serveurperso/OmniVoice-GGUF/tree/361609388ae572a820d085185bbbe2a2aac4b30e)，语言 `zh`、推理步数 `32`、种子 `1479`。

所有文件均为 24 kHz、单声道、16 位 PCM WAV。
