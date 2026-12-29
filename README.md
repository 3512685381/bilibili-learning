# bilibili-learning · B 站视频学习笔记

在 Codex 里发送一个 B 站视频链接，生成带时间索引、案例和复习题的中文 Markdown 笔记。适合学完一节技术课后按知识点复习，也可以用本地字幕或音视频整理已有课程。

## 怎么用

安装后，在希望保存笔记的项目里打开 Codex，直接粘贴视频链接。也可以显式指定任务，把下面的占位符换成真实链接。

```text
$bilibili-learning <视频链接>
请重点解释 Kafka 消费者如何提交 Offset，保留讲师的配置示例，
标出可能重复消费的场景，最后给我三道带答案的自测题。
```

默认处理链接指定的分 P，未指定时处理第一集。想学完整套课程，可以说「处理全部分 P，每集单独写笔记，另建课程总目录」。只想要文字稿时，直接说「只转写，保留时间戳」。

结果保存在当前工作目录，每次运行都会新建一个目录。

```text
视频学习/
└── 视频标题-随机后缀/
    ├── 详细学习笔记.md
    ├── 来源.json
    ├── 原始字幕.srt
    ├── 文字稿.txt
    └── images/          # 开启画面采样时生成
```

先读「详细学习笔记.md」。遇到可疑术语时，可根据时间索引对照文字稿和原视频。SRT 由程序统一排版，无字幕时来自语音识别。

## 设计思路

这个工具源于学习 Kafka 时的一个问题：怎样把长视频整理成能独立阅读、方便回查的文档？

1. **优先提取字幕。** [yt-dlp](https://github.com/yt-dlp/yt-dlp) 读取视频信息和字幕，优先使用中文，跳过弹幕。已有字幕时省去整段语音识别。
2. **没有可用字幕就本地转写。** FFmpeg 将音频解码为 16 kHz 单声道，再由 [faster-whisper](https://github.com/SYSTRAN/faster-whisper) 在 CPU 上识别。默认使用 Small，缺少该模型时查找本地 Tiny。
3. **按需查看画面。** 老师说「看这里的配置」时，文字稿容易漏掉参数。技术演示可以定时抽帧交给 Codex 查看。最多采样 64 张，短暂出现的代码可能遗漏。
4. **由 Codex 写笔记。** 按章节阅读长稿，提炼问题、原理、案例与容易混淆的条件，区分讲师内容和补充解释。保留原稿，在笔记中校正同音词，无法确认的内容标注待核实。

[素材脚本](scripts/prepare.py) 负责前三步。[Skill 指令](SKILL.md) 让当前 Codex 会话完成写作和核对，单独运行 Python 不会生成总结。无需另配总结 API 密钥。转写在本机执行，参与总结的素材会进入当前 Codex 会话。

## 在新 Mac 上安装

已测试环境为 Apple Silicon、Python 3.12 和 Codex。已安装本 Skill 的机器可以跳过本节。新机器需具备 Homebrew、Git 和仓库读取权限。

```bash
brew install uv ffmpeg yt-dlp
mkdir -p "$HOME/.codex/skills"
git clone https://github.com/3512685381/bilibili-learning.git "$HOME/.codex/skills/bilibili-learning"
V="$HOME/.local/share/bilibili-learning"
uv venv --python 3.12 "$V"
uv pip install --python "$V/bin/python" faster-whisper==1.2.1
"$V/bin/python" -c 'from huggingface_hub import snapshot_download; from pathlib import Path; snapshot_download("Systran/faster-whisper-small", local_dir=Path.home()/".local/share/bilibili-learning/model", allow_patterns=["config.json","model.bin","tokenizer.json","vocabulary.txt"])'
```

最后一步需要访问 Hugging Face，下载约 484 MB 的模型。仓库不包含模型、运行环境或浏览器登录信息。安装后新开 Codex 会话，输入 `$bilibili-learning` 检查是否可选。

## 命令行与排错

在终端执行以下命令可查看参数，或用自己的 SRT 文件离线检查素材提取。

```bash
PY="$HOME/.local/share/bilibili-learning/bin/python"
SCRIPT="$HOME/.codex/skills/bilibili-learning/scripts/prepare.py"
"$PY" "$SCRIPT" --help
"$PY" "$SCRIPT" "/path/to/lesson.srt"
```

| 情况 | 处理方式 |
| --- | --- |
| 字幕错误较多 | 视频链接加 `--audio` 强制语音识别 |
| 需要查看课件 | 视频链接或本地视频加 `--frames`，截图文件名代表秒数 |
| 需要全部分 P | 使用不含 p 参数的课程链接并加 `--all` |
| 自定义素材目录 | 加 `--out "课程资料"` |
| 视频要求登录 | 经本人授权后可加 `--browser chrome` 使用本机登录态。不要分享 Cookie，也可以提供有权使用的本地文件 |
| 找不到 model.bin | 检查安装步骤中的模型下载是否完成，确认文件位于 `~/.local/share/bilibili-learning/model/` |

## 验证记录与限制

- 用两段本地 SRT 检查了文字、时间戳和笔记生成。用合成中文语音视频验证了转写与截图。
- 测试时「消息队列」曾被识别为「消息對列」。专业术语、数值和代码需要结合上下文及原画面核对。
- 已在一个公开 B 站链接上查到字幕列表，该视频只有弹幕。真实课程从下载到成稿、整套多分 P 尚未完整验证。可访问内容取决于视频状态与账号权限。
