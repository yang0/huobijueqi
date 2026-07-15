# 货币崛起

金融科普视频系列，从货币起源讲到全球金融，用通俗易懂的方式把金融这件事从头讲清楚。

## 项目结构

```
huobijueqi/
├── episodes/                  # 各集目录
│   ├── part-01-money-origin/  # 第一篇：货币起源
│   │   ├── ep01-why-money-has-value/
│   │   ├── ep02-barter-is-hard/
│   │   └── ...
│   ├── part-02-banking-and-credit/
│   ├── part-03-bonds-and-state/
│   ├── part-04-stocks-companies-and-bubbles/
│   ├── part-05-insurance-risk-and-real-estate/
│   └── part-06-global-finance-and-crises/
├── tools/                     # 基础工具脚本
├── .tools/                    # 第三方工具（OpenMontage 等）
├── upload.py                  # YouTube 批量上传脚本
├── upload.ps1                 # PowerShell 版本上传脚本
└── episodes/upload-meta.md    # 各集标题/简介/标签元数据
```

### 每集目录结构

```
epXX-name/
├── episode.config.json        # 本集配置
├── script.md                  # 口播稿（中文）
├── script-en.md               # 口播稿（英文）
├── script-ja.md               # 口播稿（日文）
├── narration-zh.mp3           # 中文配音
├── narration-en.mp3           # 英文配音
├── narration-ja.mp3           # 日文配音
├── narration-zh.srt           # 中文字幕
├── narration-en.srt           # 英文字幕
├── narration-ja.srt           # 日文字幕
├── visuals/
│   ├── image-prompts.md       # 图片提示词 + 切图时间表
│   ├── image-prompts-batch.txt
│   ├── image-subtitle-map.md  # 图片-字幕校对表
│   ├── images/                # 图片文件
│   │   └── story/             # story 图片（序号命名）
│   └── timeline/
│       └── image-timeline.json # 自动生成的时间轴
├── output/                    # 输出目录
│   ├── EPXX.zh-with-outro.mp4 # 带片尾的中文版视频
│   └── cover_epXX.png         # 视频封面
└── renders/                   # 渲染中间产物
```

## 视频制作流程

### 1. 准备素材

- 编写口播稿 → `script.md`
- 生成多语种配音 → `narration-*.mp3`
- 生成多语种字幕 → `narration-*.srt`
- 编写图片提示词 → `visuals/image-prompts.md`
- 生成图片 → `visuals/images/story/`

### 2. 生成时间轴

```bash
python tools/validate_episode.py episodes/part-XX/epXX-name
```

校验通过后自动生成 `visuals/timeline/image-timeline.json`。

### 3. 渲染视频

使用 OpenMontage 静音视频 Skill：

```bash
python E:\projectHome\srt-img-skill\openmontage-silent-video\scripts\render_silent_video.py ^
  --timeline "episodes/part-XX/epXX-name/visuals/timeline/image-timeline.json" ^
  --images-dir "episodes/part-XX/epXX-name/visuals/images" ^
  --output "episodes/part-XX/epXX-name/output/EPXX-video.mp4" ^
  --motion-plan "motion-plan.json" ^
  --profile youtube_landscape --playbook anime-ghibli --crf 18 ^
  --transition-duration 1.0
```

参数说明：
- `--transition-duration 1.0`：1 秒叠化转场（0 = 硬切）
- `--motion-plan`：逐图动画计划（不传则默认 ken-burns）
- 输出始终无音频、无字幕

渲染后使用 ffmpeg 混入音频。

## 批量上传到 YouTube

```bash
# 安装依赖（首次）
pip install google-api-python-client google-auth-oauthlib

# 发布单集
python upload.py 1

# 发布多集
python upload.py 1-5
python upload.py 1,3,5-8,12

# 公开发布
python upload.py 1-3 --privacy public

# 预览（不实际上传）
python upload.py 1-5 --dry-run
```

上传脚本会自动：
- 查找或创建「货币崛起」YouTube 播放列表
- 选取带片尾视频 + 中文字幕 + 封面
- 从 `episodes/upload-meta.md` 读取标题/简介/标签

上传日志保存在 `upload-log.json`。

## 工具链

| 工具 | 用途 |
|---|---|
| `tools/validate_episode.py` | 校验素材完整性，生成时间轴 |
| `tools/render_episode.py` | 旧版渲染器（含音频+字幕) |
| `upload.py` | 批量上传到 YouTube |
| `upload.ps1` | PowerShell 版上传脚本 |
| OpenMontage | Remotion 视频渲染引擎 |
| youtubeuploader | YouTube API 上传工具 |

## 数据集

- 共 41 集，分 6 篇
- 每集约 1.5-2 分钟
- 三语配音 + 字幕（中/英/日）
- 每集 20-35 张 AI 生成图片

## 许可

All Rights Reserved.
