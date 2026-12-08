# 四模块接口契约（M0 · 任务 1.1）

> 约定灵感库四个模块（导入 → 存储 → 标签生产 → 召回）之间传递的数据结构，
> 让四个模块能拿同一批样例（见 `samples.json`）并行开发、最后对得上。

## 1. 数据流

```
导入 ──▶ 存储 ──▶ 标签生产 ──▶ 召回
             ▲                      ▲
        孩子搜索 / Agent 查询 ───────┘
```

## 2. 核心数据对象

### 2.1 灵感记录 Inspiration（存储的存储与输出）

| 字段 | 类型 | 说明 |
|---|---|---|
| `inspiration_id` | string | 稳定 ID，全局唯一 |
| `version` | int | 素材版本，从 1 递增；任何更新（素材或点评）都 +1 |
| `type` | enum | `music` / `text` / `image` |
| `source` | enum | 七个入口之一（见下） |
| `material` | object | 素材本体/引用（按 type 展开，见 2.2） |
| `fragments` | array | 选中的片段位置（按 type 展开，见 2.2） |
| `note` | string | 孩子点评，可空 |
| `created_at` | datetime | 首次入库时间（存储自动记） |
| `occurred_at` | datetime \| null | 发生时间（拍摄/原素材时间），可空 |
| `location` | string \| null | 地点，可空 |

`source` 枚举值：`local_audio`、`qq_music_link`、`write_text`、`pdf_excerpt`、`wechat_article`、`exhibition_photo`、`online_screenshot`。

### 2.2 material（素材引用）与 fragments（片段定位）

职责分离：`material` 只放「素材本体/引用」，`fragments` 只放「选中的片段位置」。

**material 按 type 展开：**

| type | material 字段 |
|---|---|
| `music` | `audio_ref`（音频引用）；或 `link`（QQ 音乐链接） |
| `text` | `text`（写一句）；或 `excerpt` + `pdf_ref`（PDF）；或 `excerpt` + `title` + `article_link`（公众号） |
| `image` | `photo_ref` + `audio_ref`（看展拍照）；或 `screenshot_ref` + `source_link`（线上截图） |

**fragments 按 type：**

| type | fragments 内容 |
|---|---|
| `music`（本地音频） | `[{ start_ms, end_ms }]` 选中区间 |
| `music`（QQ 音乐） | `[{ time_ms }]` 喜欢的时间点 |
| `text`（PDF） | `[{ page }]` 页码 |
| `image`（看展拍照） | `[{ shutter_pos_ms }]` 快门在录音中的位置 |
| `image`（截图） | `[{ time_point }]` 时间点 |

## 3. 四模块输入 / 输出

| 模块 | 输入 | 输出 |
|---|---|---|
| 导入 | 孩子选的素材、片段、出处、点评 | 待保存灵感 PendingInspiration |
| 存储 | 待保存灵感 + 事后补的点评 | 灵感记录 Inspiration（含 `inspiration_id`、`version`） |
| 标签生产 | 某条灵感的当前版本（Inspiration） | 标签产物 TagProduct |
| 召回 | 召回查询 RecallQuery | 召回候选 RecallCandidate |

### 3.1 待保存灵感 PendingInspiration

= Inspiration 去掉 `inspiration_id`、`version`、`created_at` 三个字段（ID 与入库时间由存储生成）。

### 3.2 标签产物 TagProduct

| 字段 | 类型 | 说明 |
|---|---|---|
| `inspiration_id` | string | 关联的灵感 ID |
| `version` | int | 对应的素材版本 |
| `tags` | array | `[{ "tag": string, "basis": string }]`，每个标签带依据（来自画面/音频/摘录/点评） |

### 3.3 召回查询 RecallQuery

| 字段 | 类型 | 说明 |
|---|---|---|
| `query` | string | 孩子的搜索词 / Agent 的创作意图 |
| `type` | enum \| null | 可选筛选：music / text / image |
| `occurred_at` | datetime \| null | 可选：按发生时间筛 |
| `location` | string \| null | 可选：按地点筛 |
| `purpose` | string \| null | 可选：按用途筛 |

### 3.4 召回候选 RecallCandidate

| 字段 | 类型 | 说明 |
|---|---|---|
| `inspiration_id` | string | 候选灵感 ID |
| `preview` | object | 预览：image 为缩略图引用，music/text 为文字摘要 |
| `hit_clues` | array | 命中线索（命中的标签或字段） |
| `capabilities` | array | 可用能力，枚举：`take_color`（取色）/ `listen`（试听）/ `open_source`（打开出处）/ `open_material`（打开原素材） |
