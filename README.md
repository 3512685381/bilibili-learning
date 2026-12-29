# bilibili-learning V2.0

在 Codex 里发送一个 B 站视频链接，得到可按时间回看的中文文字稿、字幕和学习笔记。适合技术课，也能处理本地 SRT、音频和视频。每次新解析任务都会先让你选择模式，选定后才开始处理。同一批视频只问一次，不沿用上次选择。

```text
$bilibili-learning <视频链接>
整理时重点核对 Kafka 事务、幂等和 Offset。保留高清课件截图，并解释面试容易答错的地方。
```

单独发链接默认处理指定分 P 或第一集。要整套课程，请说“处理全部分 P，每集单独写笔记，并生成课程总目录”。可点击选项或回复编号。即使请求里提到了模式，Codex 也会先展示选择。

## 选哪种模式

回复 **1 快速**、**2 标准** 或 **3 精准**。终端直接运行脚本也会询问，自动化调用请显式指定 `--mode`。

| 参数 | 处理流程 | 适用情况 |
| --- | --- | --- |
| `--mode precise` | MLX GPU 转写、Apple Vision 字幕识别、时间对齐、术语校正、原尺寸 PNG | 有硬字幕的中文视频 |
| `--mode standard` | MLX GPU 转写与术语校正 | 播客、音频、没有画面字幕的视频 |
| `--mode fast` | 优先取平台字幕，否则用 CPU 上的 faster-whisper Small，已有 Tiny 时可回退 | 快速预览 |

V1 的语音识别会把技术名词听成日常词，例如“事务”与“事物”。V2 根据标题加载消息队列、Redis、MySQL、Java 等词表，也可手动补充。精准模式保留平台字幕（如有），另行转写音频，并在邻近画面中寻找术语证据。仅在明确的规则内自动替换，其他差异交给 Codex 复核。原始文件保留，便于回查。

## 安装和升级

已验证的平台为 Apple Silicon Mac、Python 3.12、Codex。需要 Homebrew 和 Apple 命令行开发工具，运行 `swift --version` 检查。新装可执行以下命令。已有 Git 克隆的用户在技能目录执行 `git pull --ff-only`，跳过克隆，继续安装依赖和模型。非 Git 安装请先备份自定义文件。

```bash
brew install uv ffmpeg yt-dlp
mkdir -p "$HOME/.codex/skills"
git clone https://github.com/3512685381/bilibili-learning.git "$HOME/.codex/skills/bilibili-learning"
```

安装运行环境。模型通过 Hugging Face 下载，Turbo Q4 权重约 464 MB。仅使用精准和标准模式时可跳过 Small 模型。

```bash
V="$HOME/.local/share/bilibili-learning"
test -x "$V/bin/python" || uv venv --python 3.12 "$V"
uv pip install --python "$V/bin/python" mlx-whisper==0.4.3 opencc-python-reimplemented==0.1.7 faster-whisper==1.2.1
"$V/bin/python" - <<'PY'
from huggingface_hub import snapshot_download
from pathlib import Path
base = Path.home()/".local/share/bilibili-learning"
snapshot_download("mlx-community/whisper-large-v3-turbo-q4", revision="660c343bbf4e52ac257f0b7d952e5388e6f93bef", local_dir=base/"turbo", allow_patterns=["config.json","weights.npz"])
snapshot_download("Systran/faster-whisper-small",local_dir=base/"model",allow_patterns=["config.json","model.bin","tokenizer.json","vocabulary.txt"])
PY
```

新开 Codex 会话，输入 `$bilibili-learning` 检查能否调用。下载和推理以外的总结由当前 Codex 会话负责，无需单独配置总结 API 密钥。语音与 OCR 在本机执行，参与校对和总结的资料会进入 Codex 会话。仅处理有权使用的内容。

## 命令行用法

```bash
PY="$HOME/.local/share/bilibili-learning/bin/python"
SKILL="$HOME/.codex/skills/bilibili-learning"
"$PY" "$SKILL/scripts/prepare.py" --help
"$PY" "$SKILL/scripts/prepare.py" "/path/to/lesson.mp4" --terms 'Kafka,ISR,Rebalance' --out ./课程
```

- `--band 0.865,0.115` 表示从画面高度的 86.5% 处向下截取 11.5%。若字幕偏高可改为 `--band 0.78,0.20`。OCR 每秒采样两次并过滤相似帧，可能漏掉闪现字幕。画面没有字幕时请使用标准模式。
- `--frames` 给快速或标准模式额外保存截图。精准模式默认开启。全图保留可获取视频轨的原始分辨率，以秒命名，最多 64 张。PNG 避免再次有损压缩，无法恢复原片已经丢失的细节。OCR 使用独立的缩放副本。
- `--all` 配合不含 p 参数的课程链接使用。`--audio` 跳过平台字幕与画面校对。若需登录，仅在本人授权后用 `--browser chrome`，不要分享 Cookie。
- 直接传入 SRT 时按现有时间轴处理，不启动语音模型。模型文件缺失时检查上述目录。首次运行 Vision 或 MLX 可能需要等待初始化。

## 产物与复核

每次运行都在当前目录的 `视频学习/` 下新建子目录。Python 脚本生成素材和自动校对初稿，[Codex Skill](SKILL.md) 负责结合具体内容复核并编写学习笔记。

| 文件 | 用途 |
| --- | --- |
| 来源.json、文字稿.txt、原始字幕.srt、ASR.json | 核查来源、原文与时间轴。ASR.json 仅 MLX 转写时生成 |
| OCR.tsv、画面字幕.txt、平台字幕.srt | 分别为半秒帧序号及识别结果、去重字幕和可用的平台字幕 |
| 校对记录.tsv、对照复核.tsv | 查看自动变更和字符匹配比例低于 0.83 的语音片段。匹配比例仅用于筛查 |
| 校对后完整文字稿.md、校对后字幕.srt | 对齐的文字稿与字幕。标准和精准模式生成 |
| images/、高清截图索引.md | 原尺寸截图及 Codex 按需整理的截图索引 |
| 详细学习笔记.md、识别质量报告.md | 章节、案例、复习题与质量限制 |

在输出目录内可用 JSON 文件按字幕编号复核，例如 `{"2":"校对后的第二段。" }`。运行 `"$PY" "$SKILL/scripts/revise.py" . edits.json` 同步更新 Markdown 与 SRT，原时间码不变。脚本会保留首次修改前的字幕。没有逐字人工参考稿时，请不要把跨来源相似度当成全片准确率。

## 测试

在仓库根目录运行 `PYTHONPATH=scripts "$PY" -m unittest discover -s tests`。测试使用合成文本，覆盖领域隔离、邻近字幕校正、时间码保留和无效编号。仓库不包含用户课程、模型、浏览器凭据或本地学习笔记。

### 对比两个版本

先从原视频选定参考字幕，按「秒数 空格 短句」保存为 UTF-8 文本，每行一个样本。术语和普通短句分开统计，排除调参片段。

```bash
"$PY" "$SKILL/scripts/benchmark.py" 参考.txt 旧版.srt 新版.srt
```

程序拼接与参考点前 3 秒至后 4 秒相交的字幕，统一简繁和大小写，去除标点与空格后检查参考文字是否完整出现。长字幕会带入时间窗外的字词。这项检查衡量局部命中情况，不等同于字错误率或对全片的独立评测。

### V2.0 单课验证

用一节约 54 分钟的消息队列课复测。固定抽取 20 条短句和 25 个术语位置，用画面字幕核对，排除早期调参片段。术语位置由画面文字辅助选择，样本小且偏向能看清字幕的位置。

| 阶段 | 短句命中 | 术语位置命中 |
| --- | ---: | ---: |
| V1 Small | 10/20 | 17/25 |
| V2 Turbo Q4 原始转写 | 16/20 | 18/25 |
| 首轮自动校对 | 16/20 | 21/25 |
| 扩充规则后重测 | 17/20 | 22/25 |
| 本次课程经 Codex 复核的成稿 | 17/20 | 25/25 |

后两行已经参考过该片的错误，不能作为独立测试结果。语音中「一百」与字幕中「100」也会被计为未命中。该次完整转写使用 MLX GPU，OCR 处理同源 720p 画面，截图使用 1080p 视频轨。另用 36 秒样片验证一体化流程。不同课程的口音、字幕位置、术语和视频源质量都会影响结果。
