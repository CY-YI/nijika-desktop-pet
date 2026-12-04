# 虹夏 GPT-SoVITS 日语提示音

> 公开仓库只提交本说明、台词表和 `voice-channel.json`。下列 58 个 WAV 属于个人使用的角色语音衍生素材，已由 `.gitignore` 排除，不上传 GitHub；从公开仓库克隆后需要自行放入有权使用的音频才能播放。授权边界见 [第三方声明](../../../../THIRD_PARTY_NOTICES.md)。

> 下表中的 `.wav` 链接只在本地语音包存在时有效；在公开仓库中点击会显示 404，这是刻意不公开音频的结果，不代表文件缺失。

这组音频在本机用 Genie-TTS 和虹夏专用的 GPT-SoVITS v2ProPlus `nijika-v1-1` 合成。模型发布者使用动画中的虹夏配音进行微调，模型库标注的许可为 CC BY-NC-SA 4.0。[模型说明与试听](https://github.com/lpkpaco/Bocchi-The-Rock-GPT-SoVITS-Models#nijika-ichiji) · [权重来源](https://huggingface.co/lpkpaco/Bocchi-The-Rock-GPT-SoVITS-Models)

| 文件 | 用途 | 台词 |
| --- | --- | --- |
| `greeting-ja.wav` | 问候 | おはよう！今日も一緒にがんばろうね。 |
| `task-complete-ja.wav` | 任务完成 | できたよ！時間があるときに、結果を見てみてね。 |
| `ask-choice-ja.wav` | 选择提示 | ちょっと聞きたいことがあるんだけど、どれがいい？ |
| `text-reply-ja.wav` | 等待文字回复 | お返事、待ってるね。 |
| `take-a-break-ja.wav` | 休息提醒 | おつかれさま！ちょっと休憩して、お水でも飲もう。 |

## 互动台词

摸头、轻戳脸颊、坐姿小舞、喂点心、递水和专注结束各有两条日语样音，供试听和挑选。

| 场景 | 文件 | 实测时长 | 台词 |
| --- | --- | --- | --- |
| 摸头 | [pet-head-01-ja.wav](interaction/pet-head-01-ja.wav) | 8.12 秒 | えへへ、なでなでありがとう。よーし、今日の応援係は、いつもより元気にいきます！ |
| 摸头 | [pet-head-02-ja.wav](interaction/pet-head-02-ja.wav) | 9.80 秒 | ふふ、なでてもらうと落ち着くなあ。きみも肩の力を抜いて、ふーっと息を吐いてみて。急がなくて大丈夫だよ。 |
| 轻戳脸颊 | [poke-cheek-01-ja.wav](interaction/poke-cheek-01-ja.wav) | 4.80 秒 | わっ、びっくりした！急にツンツンされたら、ドラムのカウントを忘れちゃうよ。 |
| 轻戳脸颊 | [poke-cheek-02-ja.wav](interaction/poke-cheek-02-ja.wav) | 10.12 秒 | そこ、元気のスイッチじゃないんだけどなあ。あれ？ちょっと元気が出たかも。こほん、今のは内緒ね。 |
| 坐姿小舞 | [dance-01-ja.wav](interaction/dance-01-ja.wav) | 5.80 秒 | ワン、ツー、さん、はい！座ったままでも、リズムに乗れば立派なミニライブだよ。 |
| 坐姿小舞 | [dance-02-ja.wav](interaction/dance-02-ja.wav) | 7.00 秒 | じゃじゃーん、ここだけのミニライブ！お客さんはひとりだけ。だから今日は、いちばんいい席で見ていってね。 |
| 喂点心 | [feed-01-ja.wav](interaction/feed-01-ja.wav) | 8.96 秒 | わあ、おやつだ！いただきまーす。もぐもぐ……よし、応援する元気が戻ってきたよ。 |
| 喂点心 | [feed-02-ja.wav](interaction/feed-02-ja.wav) | 8.24 秒 | もぐもぐ……ふふっ、今のひと口で元気メーターがぐーんと上がったよ。ありがと。このおやつ、いい仕事するねえ。 |
| 递水 | [drink-01-ja.wav](interaction/drink-01-ja.wav) | 6.68 秒 | ごくごく……はぁ、すっきり！ありがと。きみも一緒に、水分補給しようね。 |
| 递水 | [drink-02-ja.wav](interaction/drink-02-ja.wav) | 8.48 秒 | わあ、ちょうどのどが渇いてたんだ。まずは私がひと口。はい、次はきみの番。ふたりでちょっと休憩しよう。 |
| 专注结束 | [focus-done-01-ja.wav](interaction/focus-done-01-ja.wav) | 6.76 秒 | おつかれさま、集中タイム完走！虹夏から、小さな拍手を送ります。ぱちぱちぱち！ |
| 专注结束 | [focus-done-02-ja.wav](interaction/focus-done-02-ja.wav) | 9.16 秒 | 今日の分、またひとつ前に進んだね。次のことはいったん置いといて、思いっきり伸びをして、ひと息。休むのも大事な仕事だよ。 |

文件均使用日语文本和日语参考音频合成，格式为 32 kHz、单声道、16 位 PCM WAV。

## 二期新增（2026-12-05）

二期把固定语音从 17 个 WAV 扩到 46 个，新增时段问候、独立喝水提醒、专注开始与休息结束，并为任务和六类互动补了轮换台词。所有文件统一做了响度归一（约 -16 LUFS，峰值 -1.5 dB），格式仍为 32 kHz、单声道、16 位 PCM WAV。

| 事件 | 文件 | 时长 | 台词 |
| --- | --- | --- | --- |
| `task.complete` | `task-complete-02-ja.wav` | 3.48 秒 | おつかれさま！ちゃんと最後までやり切ったね。えらいえらい！ |
| `task.complete` | `task-complete-03-ja.wav` | 5.64 秒 | 終わったよー！ふふ、今日の仕事もいい感じ。ちょっと伸びをしよう？ |
| `task.choice` | `ask-choice-02-ja.wav` | 3.44 秒 | ねえねえ、どっちにする？私はどっちでも付き合うよ。 |
| `task.choice` | `ask-choice-03-ja.wav` | 5.12 秒 | 選択肢が出てるよ。焦らなくていいから、ゆっくり選んでね。 |
| `task.text_reply` | `text-reply-02-ja.wav` | 3.80 秒 | 返事、待ってるね。あ、急かしてないよ、本当だよ？ |
| `task.text_reply` | `text-reply-03-ja.wav` | 2.44 秒 | きみの言葉、聞かせて。ちゃんと待ってるからね。 |
| `daily.greeting.morning` | `greeting-morning-01-ja.wav` | 3.72 秒 | おはよう！今日も一緒に、いい一日にしようね。 |
| `daily.greeting.morning` | `greeting-morning-02-ja.wav` | 3.72 秒 | おはよう！朝のうちにひとつ片づけると、気分がいいよ。 |
| `daily.greeting.noon` | `greeting-noon-01-ja.wav` | 3.60 秒 | お昼だよ！ちゃんと食べた？午後もぼちぼちいこうね。 |
| `daily.greeting.noon` | `greeting-noon-02-ja.wav` | 4.44 秒 | お昼休み、ちゃんと取ってる？少し休むと、午後が楽になるよ。 |
| `daily.greeting.evening` | `greeting-evening-01-ja.wav` | 4.88 秒 | こんばんは！今日もおつかれさま。夜は無理しすぎないでね。 |
| `daily.greeting.evening` | `greeting-evening-02-ja.wav` | 4.48 秒 | 夜になったね。今日できたことを、ひとつだけ褒めてから休もう？ |
| `daily.greeting.night` | `greeting-night-01-ja.wav` | 4.44 秒 | こんな時間まで起きてるの？ほどほどにして、ちゃんと寝てね。 |
| `daily.greeting.night` | `greeting-night-02-ja.wav` | 5.00 秒 | 夜更かしさんだね。明日のきみのために、そろそろ休もう？ |
| `daily.water` | `water-01-ja.wav` | 2.96 秒 | そろそろお水を飲もうね。はい、ひと口。 |
| `daily.water` | `water-02-ja.wav` | 4.00 秒 | 水分補給の時間だよ。きみの体、大事にしてあげて。 |
| `daily.break` | `take-a-break-02-ja.wav` | 4.32 秒 | ちょっと休憩！肩を回して、深呼吸。はい、ワン・ツー。 |
| `daily.break` | `take-a-break-03-ja.wav` | 4.36 秒 | 休むのも練習のうちだよ。5分だけ、ぼーっとしよう？ |
| `focus.start` | `focus-start-01-ja.wav` | 4.88 秒 | よーい、スタート！25分、一緒に集中しようね。 |
| `focus.start` | `focus-start-02-ja.wav` | 3.92 秒 | 集中タイム、始めるよ。終わったら拍手するからね。 |
| `focus.break_done` | `focus-break-done-01-ja.wav` | 3.52 秒 | 休憩おわり！さあ、次の一歩を始めようか。 |
| `focus.break_done` | `focus-break-done-02-ja.wav` | 2.44 秒 | 充電完了！また一緒にがんばろ。 |
| `interaction.pet` | `interaction/pet-head-03-ja.wav` | 3.12 秒 | えへへ、今日はちょっとだけ甘えちゃおうかな。 |
| `interaction.poke` | `interaction/poke-cheek-03-ja.wav` | 4.56 秒 | うわっ、またつついた！もう、しょうがないなあ。 |
| `interaction.dance` | `interaction/dance-03-ja.wav` | 4.96 秒 | せーの、はい！…ふふ、きみも一緒に踊る？ |
| `interaction.feed` | `interaction/feed-03-ja.wav` | 4.52 秒 | おいしい！これ、私の好きなやつ。ありがとね。 |
| `interaction.drink` | `interaction/drink-03-ja.wav` | 4.28 秒 | はぁ、生き返るー。きみもひと口どう？ |
| `interaction.focus_done` | `interaction/focus-done-03-ja.wav` | 3.00 秒 | 完走、おめでとう！はい、ぎゅーって褒めてあげる。 |
| `system.voice_on` | `voice-on-ja.wav` | 3.32 秒 | 音声、オンにしたよ。これから、いっぱい話すね。 |

## 三期新增（2026-12-05）

三期补齐了点头、摇头、提起晃晃三个互动，以及番茄钟暂停/继续和亲密度升级语音。语音包达到 58 个 WAV / 58 个变体、25 个事件；新增文件同样做 -16 LUFS 响度归一。

| 事件 | 文件 | 时长 | 台词 |
| --- | --- | --- | --- |
| `interaction.nod` | `interaction/nod-01-ja.wav` | 3.36 秒 | うんうん、ちゃんと聞いてるよ。それで、それで？ |
| `interaction.nod` | `interaction/nod-02-ja.wav` | 2.24 秒 | はい、了解！その調子でいこうね。 |
| `interaction.shake` | `interaction/shake-01-ja.wav` | 3.80 秒 | ちがうよー、頭を振ったら、ちょっと目が回っちゃった。 |
| `interaction.shake` | `interaction/shake-02-ja.wav` | 4.32 秒 | ふふ、だめだめ。そういうときは、一回深呼吸だよ。 |
| `interaction.lift` | `interaction/lift-01-ja.wav` | 3.52 秒 | わわっ、持ち上げないでよ。落としたら怒るからね？ |
| `interaction.lift` | `interaction/lift-02-ja.wav` | 3.92 秒 | うーん、高いところはちょっと苦手。おろして、おろして。 |
| `focus.pause` | `focus-pause-01-ja.wav` | 4.40 秒 | ちょっと休憩だね。肩の力を抜いて、また後で続きをやろう。 |
| `focus.pause` | `focus-pause-02-ja.wav` | 4.72 秒 | 一時停止、了解。飲み物でも持ってきて、ひと息つこう。 |
| `focus.resume` | `focus-resume-01-ja.wav` | 2.52 秒 | おかえり！じゃあ、続きからいこうか。 |
| `focus.resume` | `focus-resume-02-ja.wav` | 3.48 秒 | 再スタート！集中モード、もう一回入るよ。 |
| `companion.level_up` | `companion-level-up-01-ja.wav` | 5.28 秒 | ねえ、なんか私たち、前より仲良くなった気がしない？これからもよろしくね。 |
| `companion.level_up` | `companion-level-up-02-ja.wav` | 5.32 秒 | きみと過ごす時間、けっこう好きだなあ。次の目標も、一緒に頑張ろう。 |

## 语音通道

`voice-channel.json` 是桌宠读取的清单。每个事件可登记 1–8 个相对 WAV 路径；同一事件会按顺序轮换，缺失的文件自动跳过。新增同一场景的台词只需要放入 WAV 并在 `variants` 中追加路径，不需要改 Python 触发代码。

已登记的事件包括 `task.choice`、`task.text_reply`、`task.complete`、`daily.greeting`、`daily.greeting.morning`、`daily.greeting.noon`、`daily.greeting.evening`、`daily.greeting.night`、`daily.break`、`daily.water`、`focus.start`、`focus.break_done`、`focus.pause`、`focus.resume`，以及 `interaction.pet`、`interaction.poke`、`interaction.nod`、`interaction.shake`、`interaction.dance`、`interaction.lift`、`interaction.feed`、`interaction.drink`、`interaction.focus_done`、`companion.level_up`、`system.voice_on`。路径必须留在本语音包目录内，且只接受 `.wav`。

正式桌宠构建只会复制本目录的现有 WAV、清单和说明，不会打包 GPT-SoVITS 权重或训练环境。公开仓库不含这些 WAV；干净克隆的构建会保留清单，但不会产生语音，直到本机语音包补齐。

本地模型、运行环境和 `synthesize.py` 位于 `D:\声音模拟\environment\GPT-SoVITS-Nijika`。使用该目录中的 `.venv\Scripts\python.exe` 运行 `synthesize.py`，依次传入 `ja`、日语台词和 WAV 的输出路径。
