# 货币崛起视频制作 README

这个项目用于批量制作“小红书女性向”的金融知识视频。当前第一集已经整理成样板集，后续每一集都按同一套目录、命名、配置和脚本制作。

核心原则：

- 每集都有独立目录。
- 每集只读取自己的 `episode.config.json`。
- 图片切换节奏以 `visuals/image-prompts.md` 里的“切图节奏总览”为准。
- 音频长度以 `media/audio/narration.mp3` 为准。
- 图片必须按文件名序列号对应时间轴：`001.png`、`002.png`、`003.png`。
- 渲染前必须先校验。

## 1. 项目结构

```text
huobijueqi/
  README.md
  avarta.png
  docs/
    video-production-standard.md
    video-production-workflow.md  ← 单集制作流水线
  tools/
    validate_episode.py
    render_episode.py
  episodes/
    part-01-money-origin/
      ep01-why-money-has-value/
        episode.config.json
        script.md
        media/
          audio/
            narration.mp3
          subtitles/
            narration.srt
        visuals/
          image-prompts.md
          image-subtitle-map.md
          images/
            story/
              001.png
              002.png
              ...
          timeline/
            image-timeline.json
        renders/
          openmontage/
            ep01-why-money-has-value-final.mp4
            render-report.md
            review-frames/
```

第一集样板目录：

```text
episodes/part-01-money-origin/ep01-why-money-has-value/
```

更详细的制作规范见：

```text
docs/video-production-standard.md
```

## 2. 制作一集视频的完整流程

### 第一步：创建新集目录

建议直接复制第一集样板目录，然后改名。

例如要做第二集：

```powershell
Copy-Item -Recurse `
  .\episodes\part-01-money-origin\ep01-why-money-has-value `
  .\episodes\part-01-money-origin\ep02-no-money-barter
```

复制后，进入新目录，修改：

```text
episode.config.json
script.md
media/audio/narration.mp3
media/subtitles/narration.srt
visuals/image-prompts.md
visuals/images/story/*.png
```

注意：复制样板后，旧的 `renders/openmontage/` 可以删除，避免误看上一集成片。

```powershell
Remove-Item -Recurse -Force .\episodes\part-01-money-origin\ep02-no-money-barter\renders\openmontage
```

### 第二步：修改 `episode.config.json`

每集必须有自己的配置文件。

重点改这些字段：

```json
{
  "episode_id": "ep02-no-money-barter",
  "title": "如果世界上没有钱",
  "part": "part-01-money-origin",
  "expected_image_count": 19
}
```

如果这一集不是 19 张图，也要同步改：

```json
"expected_image_count": 19
```

并保证：

- `scene_motion.animations` 数量等于图片数量
- `scene_motion.particles` 数量等于图片数量

### 第三步：写口播稿

口播稿放在：

```text
script.md
```

建议结构：

```markdown
# EP02《如果世界上没有钱》

## 口播稿

如果世界上没有钱，人类交易会有多麻烦？
...
```

口播稿确定后，再生成音频。

### 第四步：放入音频和字幕

音频固定放这里：

```text
media/audio/narration.mp3
```

字幕固定放这里：

```text
media/subtitles/narration.srt
```

注意：

- 文件名必须是 `narration.mp3` 和 `narration.srt`。
- 如果原始文件叫 `7月3日.mp3`，复制或重命名成 `narration.mp3`。
- 成片最终时长以音频为准，不以 SRT 的最后一句为准。

### 第五步：编写图片提示词和切图节奏

图片提示词文件固定放这里：

```text
visuals/image-prompts.md
```

这个文件必须包含“切图节奏总览”表格。脚本会从表格中读取每张图的时间段。

格式示例：

```markdown
## 切图节奏总览

| 图号 | 时间段 | 时长 | 类型 | 阿币位置 | 景别 |
|---:|---:|---:|---|---|---|
| 01 | 00:00.000-00:03.300 | 3.3s | 表演型 | 居中 | 特写 |
| 02 | 00:03.300-00:06.566 | 3.3s | 教学型 | 右侧 | 近景 |
```

时间格式可以是：

```text
00:03.300
01:12.500
00:01:12.500
```

规则：

- 图号必须从 `01` 连续到最后一张。
- 每一行时间段必须连续，不能重叠。
- 最后一张图的结束时间不要超过音频长度。
- 前 30 秒建议 3 秒左右换图。
- 后面单张图尽量不要超过 8 秒。

### 第六步：生成图片

图片放这里：

```text
visuals/images/story/
```

命名必须严格连续：

```text
001.png
002.png
003.png
...
019.png
```

非常重要：

- 文件名顺序就是视频播放顺序。
- `001.png` 对应 `image-prompts.md` 表格里的第 1 行。
- `002.png` 对应第 2 行。
- 不要用 `1.png`、`01.png`、`图1.png`。
- 不要缺号。
- 不要多放无关 PNG。

图片规格建议：

- 16:9 横屏
- 推荐分辨率：`1920x1080` 或更高 16:9
- 第一集当前图片是 `2848x1600`

### 第七步：运行校验

在项目根目录运行：

```powershell
python .\tools\validate_episode.py .\episodes\part-01-money-origin\ep01-why-money-has-value
```

如果是第二集，就改路径：

```powershell
python .\tools\validate_episode.py .\episodes\part-01-money-origin\ep02-no-money-barter
```

校验会检查：

- `episode.config.json` 是否存在
- 音频是否存在
- 字幕是否存在
- 图片提示词是否存在
- 图片数量是否正确
- 图片是否从 `001.png` 连续到 `019.png`
- 图片是否为 16:9
- 时间轴是否连续
- 最后一张图是否超过音频长度

校验通过后，会自动生成：

```text
visuals/timeline/image-timeline.json
visuals/image-subtitle-map.md
```

其中 `image-subtitle-map.md` 是人工校对用的图片-字幕对照表，不参与后期渲染。你可以打开它检查：

- 每张图是否对应正确字幕
- 图片切换点是否合理
- 是否有某句字幕落在错误图片下
- 是否需要调整 `visuals/image-prompts.md` 里的时间段

如果校验失败，先根据错误信息修复，不要直接渲染。

### 第八步：渲染视频

校验通过后，在项目根目录运行：

```powershell
python .\tools\render_episode.py .\episodes\part-01-money-origin\ep01-why-money-has-value
```

渲染脚本会自动完成：

- 读取 `episode.config.json`
- 重新校验素材
- 读取 `visuals/image-prompts.md` 的时间表
- 生成 `visuals/timeline/image-timeline.json`
- 生成 `visuals/image-subtitle-map.md`
- 复制图片到 OpenMontage public 目录
- 复制音频到 OpenMontage public 目录
- 生成 OpenMontage props
- 用 Remotion 渲染底片
- 用 FFmpeg 烧录黄字黑边字幕
- 按音频时长裁切最终视频
- 生成 ffprobe 信息
- 抽取审片帧
- 生成渲染报告

### 第九步：查看成片

最终成片在：

```text
renders/openmontage/<episode-id>-final.mp4
```

第一集当前成片：

```text
episodes/part-01-money-origin/ep01-why-money-has-value/renders/openmontage/ep01-why-money-has-value-final.mp4
```

渲染报告：

```text
renders/openmontage/render-report.md
```

审片帧：

```text
renders/openmontage/review-frames/
```

建议每次渲染后先看：

```text
render-report.md
review-frames/frame_01.png
review-frames/frame_02.png
review-frames/frame_03.png
```

确认没问题后再看完整视频。

## 3. 第一集样板的当前状态

第一集目录：

```text
episodes/part-01-money-origin/ep01-why-money-has-value/
```

已完成：

- 标准配置：`episode.config.json`
- 标准音频：`media/audio/narration.mp3`
- 标准字幕：`media/subtitles/narration.srt`
- 标准图片提示词：`visuals/image-prompts.md`
- 标准图片目录：`visuals/images/story/001.png` 到 `019.png`
- 标准时间轴：`visuals/timeline/image-timeline.json`
- 图片字幕校对表：`visuals/image-subtitle-map.md`
- 通用脚本渲染成片：`renders/openmontage/ep01-why-money-has-value-final.mp4`

第一集也保留了旧目录，例如：

```text
audio/
prompts/
subtitles/
```

这些是历史素材。新流程优先使用：

```text
media/
visuals/
episode.config.json
```

## 4. 常见问题

### 图片顺序不对

检查：

```text
visuals/images/story/
```

必须是：

```text
001.png
002.png
003.png
...
019.png
```

脚本不会根据图片内容判断顺序，只看文件名。

### 切图节奏不对

修改：

```text
visuals/image-prompts.md
```

里的“切图节奏总览”表格。

改完后重新运行：

```powershell
python .\tools\validate_episode.py <episode-dir>
python .\tools\render_episode.py <episode-dir>
```

不要直接手改 `visuals/timeline/image-timeline.json`，因为下次校验会重新生成它。

### 校验提示图片数量不对

检查两处：

```text
episode.config.json
visuals/images/story/
```

如果配置里写的是：

```json
"expected_image_count": 19
```

那图片目录就必须正好有 `001.png` 到 `019.png`。

### 字幕样式想调整

当前字幕样式是：

```text
xhs-yellow-black-outline
```

特点：

- 黄字
- 黑边
- 加粗
- 居底

配置位置：

```json
"style": {
  "subtitle_preset": "xhs-yellow-black-outline"
}
```

具体参数在：

```text
tools/render_episode.py
```

里的 `SUBTITLE_PRESETS`。

### 已经有旧的 `openmontage_render_ep01.py` 怎么办

第一集里的旧入口已经改成兼容入口，内部会调用新的通用脚本。

所以这条旧命令仍然可以用：

```powershell
python .\episodes\part-01-money-origin\ep01-why-money-has-value\openmontage_render_ep01.py
```

但推荐以后统一用：

```powershell
python .\tools\render_episode.py <episode-dir>
```

## 5. 后续推荐工作流

每做一集，按这个顺序走：

1. 复制第一集样板目录。
2. 修改 `episode.config.json`。
3. 写或替换 `script.md`。
4. 生成音频，保存为 `media/audio/narration.mp3`。
5. 生成字幕，保存为 `media/subtitles/narration.srt`。
6. 写 `visuals/image-prompts.md`，尤其是“切图节奏总览”。
7. 生成图片，放入 `visuals/images/story/001.png` 到 `019.png`。
8. 运行 `validate_episode.py`。
9. 运行 `render_episode.py`。
10. 查看 `render-report.md`、审片帧和最终 MP4。

只要每一集都遵守这套流程，后续批量制作会稳定很多。
