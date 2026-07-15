# 《钱是怎么统治世界的：金融史入门》

这是系列视频的生产目录。内容按篇章和集数组织，方便后续批量生成配音、字幕、图片和 HyperFrames 视频。

## 当前结构

```text
episodes/
  part-01-money-origin/
    ep01-why-money-has-value/
    ep02-barter-is-hard/
    ep03-why-gold-was-money/
    ep04-paper-money-replaces-gold/
    ep05-ledger-over-coins/
  part-02-banking-and-credit/
    ep06-what-did-banks-do-first/
    ep07-how-banks-create-money/
    ep08-what-is-interest/
    ep09-why-bank-runs-are-dangerous/
    ep10-how-credit-amplifies-booms/
    ep11-how-credit-creates-crises/
  part-03-bonds-and-state/
    ep12-why-states-borrow-money/
    ep13-what-is-a-bond/
    ep14-who-borrows-cheaper/
    ep15-how-bond-markets-discipline-states/
    ep16-why-wars-are-financial-contests/
    ep17-why-rates-and-bond-prices-move-opposite/
    ep18-are-government-bonds-safe/
  part-04-stocks-companies-and-bubbles/
    ep19-what-is-a-stock/
    ep20-why-companies-issue-stock/
    ep21-how-shareholders-make-money/
    ep22-how-stock-markets-fund-innovation/
    ep23-how-bubbles-form/
    ep24-why-smart-people-make-bubble-mistakes/
    ep25-what-happens-when-bubbles-burst/
    ep26-is-the-stock-market-a-casino/
  part-05-insurance-risk-and-real-estate/
    ep27-why-insurance-exists/
    ep28-can-risk-be-calculated/
    ep29-why-pensions-are-financial/
    ep30-why-homes-became-core-wealth/
    ep31-how-mortgages-changed-everything/
    ep32-why-real-estate-bubbles-are-dangerous/
    ep33-why-housing-does-not-rise-forever/
  part-06-global-finance-and-crises/
    ep34-how-global-finance-connects/
    ep35-why-exchange-rates-move/
    ep36-why-the-dollar-matters/
    ep37-why-financial-crises-spread/
    ep38-what-happened-in-2008/
    ep39-why-governments-rescue-markets/
    ep40-will-finance-get-safer/
    ep41-how-ordinary-people-should-understand-finance/
```

## 工作流

每集制作流程见 [`docs/video-production-workflow.md`](../docs/video-production-workflow.md)。

快速索引：

| 步骤 | 命令/工具 | 参考 |
|:---|:---|---:|
| 写口播稿 | `script.md` | 手动编写 |
| 设计关键帧 | — | 参考字幕 + 口播稿，输出 JSON |
| 生成图片 | `doubao-img` CLI | 先上传三视图再批量 |
| 准备译文 | `script-en.md` / `script-ja.md` | 手动翻译 |
| 三语音频+字幕 | `volc-tts multi --align` | 自动对齐时长 |
| 修复外文字幕 | `bun gen_srt.ts` | 从原文生成，跳过 ASR |
| 渲染视频 | `render_episode.py` | OpenMontage，不烧字幕 |
| 整理成品 | `output/` | EPXX.mp4 + 各语种音频/字幕 |

## 文件命名约定

- 篇章目录：`part-XX-topic-slug`
- 单集目录：`epXX-topic-slug`
- 口播稿：`script.md`
- 音频：`audio/narration.wav`
- 字幕草稿：`subtitles/draft.srt`
- 字幕最终版：`subtitles/final.srt`
- 图片提示词：`prompts/image-prompts.md
