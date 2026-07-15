# 第一篇：货币的诞生

主题：让观众明白，钱不是纸，钱是信任。

## 目录与状态

| 集数 | 目录 | 标题 | 状态 |
|---|---|---|---|
| 01 | `ep01-why-money-has-value` | 钱为什么值钱？ | 已有口播、音频、字幕、HyperFrames 样片 |
| 02 | `ep02-barter-is-hard` | 没有钱的世界有多麻烦？ | 口播稿完成 |
| 03 | `ep03-why-gold-was-money` | 黄金为什么曾经是钱？ | 口播稿完成 |
| 04 | `ep04-paper-money-replaces-gold` | 纸币为什么能代替黄金？ | 口播稿完成 |
| 05 | `ep05-ledger-over-coins` | 账本比金币更重要？ | 口播稿完成 |

## 每集目录约定

```text
epXX-english-slug/
  script.md              # 口播稿、记忆钩子、下一集钩子、视觉提示
  audio/                 # 配音输出，统一命名 narration.wav
  subtitles/             # SRT/VTT/转写 JSON
  prompts/               # 图片提示词、参考图说明
  hyperframes/           # 对应视频工程；只有进入制作阶段才需要
```

命名原则：

- 目录名用英文 slug，方便脚本、CLI、URL 和批处理。
- 文件内容保留中文标题和中文口播。
- 每集核心稿件统一叫 `script.md`，避免 `口播稿-final-v3-新.md` 这种会让后续自己都迷路的名字。
- 配音统一叫 `audio/narration.wav`。
- 字幕草稿统一叫 `subtitles/draft.srt`，最终字幕可命名 `subtitles/final.srt`。
