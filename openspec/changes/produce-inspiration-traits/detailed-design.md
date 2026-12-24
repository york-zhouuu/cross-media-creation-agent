# 从一段口述生产可被找回、解释和纠正的线索

[概要设计](design.md) · [影响分析](impact.md) · [任务](tasks.md) · [审阅](review.md)

## 顺着孩子一次查找倒推

孩子只说“车一开，窗上的光往后跑”，没有打字。搜“有移动感的照片”时，先打开圈出的窗户，展示“根据口述里的‘往后跑’”，能听到快门前后的原声。若他说听错了，改完再查，应能看出旧依据已经退出。这个例子用固定语句和人工纠正验收。真实中文样本另用“下午5点”到“17:00”的路径核对自动识别。

| 想核对的东西 | 读哪个结果 | 能继续追到哪里 |
| --- | --- | --- |
| 当时选中的窗户 | `search_capture.matches[].target` 和 `mode=image` | `open_capture` 打开区域及其原图。无框时指向整图 |
| 为什么出现 | `traits[].source` 是产生线索的对象，`id/version` 是命中特质 | 按来源 `read_traits`，按特质 `trace_trait` 查引用、反馈和父特质。普通字面命中可以没有 `traits` |
| 当时说了什么 | 对应表达的 `notes[].transcription`，转写引用和 `derived_from` | 区分机器文本和本人纠正。取口述字节回听，`shutter_ms` 仅定位这段录音中的快门 |
| 这段话指向谁 | `expression.sources` → 区域 `span.asset` 或整张 `asset` | 都是固定 ID 与版本。新问法不改变图像坐标，口述中的“下午5点”不改拍摄时间 |

## T1 写入、领取与发布

对应[基础特质规格](specs/inspiration-traits/spec.md)。[R1](../add-inspiration-records-and-sound-capture/detailed-design.md) 写正式 `asset/span/expression` 时，[Library._put](../../../tonggan/records.py) 同事务登记 `trait_jobs`。关停特质、撤回记录、草稿、仅改变独立收藏、临时试用不产生这种新任务。手机 [M3](../pair-mobile-capture-relay/detailed-design.md) 沿用同一路径，收件回执不等分析。

| 状态 | 谁推进、何时可见 | 失败后如何继续 |
| --- | --- | --- |
| `disabled / not_indexed` | 停用或旧版本没有任务。仍可按长期 ID 取原件和按原文字面查找 | 开启后按需补算旧记录，不补授转写许可 |
| `pending → running` | [Jobs.claim](../../../tonggan/traits/jobs.py) 按归属、目标、版本领取。写事务只持有领取步骤，随机令牌和 120 秒租期约束发布 | MCP 后台连接、电脑接收后处理或 CLI 均可消费。中断后租期届满可重领，旧令牌不能覆盖新任务 |
| `ready / no_evidence` | 事务外提取，`finish` 开新事务核对令牌、输入和上游引用，当前结果才写历史 | 可读但没有有效线索时保留原因。时长可用而声响不可分时也可能已有时长特质，须看具体结果 |
| `unavailable / failed / stale` | 未授权、模型缺失、不可读、处理异常或版本已过期分别反馈 | 修复后重试可用输入。过期结果不发布，查新版本。失败不能让整批停下 |

[索引](../../../tonggan/traits/index.py)由 `trait_jobs`、`trait_history`、`trait_feedback` 构成。队列主键为 `owner,target,version`，流水线记录为 `local-2`。发布按归属、结果族、目标引用和规范化标签生成身份。相同有效内容复用引用，改变时增加特质版本，整批替换只停用同目标、同版本、同族未再出现的结果。`inputs` 从库递归展开原件和关联表达，拒绝循环。查特质时重新核对来源、字节、父版本和反馈。上游变旧则留历史，失去访问权时不能把衍生结论作为可用结果。

### 输入不同，生成方式也不同

| 输入 | 生产方法与证据 | 消费限制 |
| --- | --- | --- |
| WAV 整体或区间 | [acoustic](../../../tonggan/traits/acoustics.py) 记录 `duration`、可分离声响起点和间隔。证据标原声起止毫秒，起点以选段为零，间隔单位 ms | 节奏方向可供搜索。单点、外链、静音或不可分辨的声响不伪造节奏，手动方案标来源 |
| 图片整体或局部 | [colors](../../../tonggan/traits/visual.py) 保留区域、sRGB 色值、样本数与占比。重看可补暗部占比和横向亮区间距 | 亮区位置相对本区域宽度，不认定为具体物体或真实移动 |
| 自写、摘录或点评 | [concepts](../../../tonggan/traits/language.py) 按原文提取引用、对象、比喻、重复词及有限改写。记录作者、手录标志、页码和字符区间 | 只处理实际可读内容。PDF 原件没有摘录时不猜全文。保留的 Codex 提议标明提出方 |
| 获准的口述 | 先生成 T2 转写，再从这一版文字提取短句、方向、变化、主体和时间 | 转写未就绪时可回听。搜索“移动感”不能视为图像本身证明发生了运动 |

开放标签没有固定词表，维度可为空或取疏密、重复、强弱、方向、变化、留白。每个特质需有 `label/method/method_version/producer/evidence`。结构化 `value` 必须带类型、单位和基准。当前用规则和测量，embedding 仅是未来选项，不是启动依赖。

## T2 一段语音只用这一次许可

对应[拍照说一句](specs/photo-voice-recall/spec.md)。M2 或桌面把 `voice`、可选 `shutter_ms` 和布尔 `transcribe` 给 [collect](../../../tonggan/capture.py)。对照片多个框只绑定 `note_index` 指定的对象。快门必须来自本次相机，满足 `0 ≤ shutter_ms < duration_ms`。换录音重新征求同意，保留原草稿可恢复原选择。

1. 获准时才在本条语音表达写 `auto_transcribe=true`。没有同意、没有安装、超时、听不清分别保留录音，允许回听、补写或主动重试。页面用 `capture_action` 的 `retry_transcript` 复核当前目标包含这条语音且已获准，再按原引用入队。`correct_transcript` 还要验证显示的转写引用仍是当前版本。不能在重试时默许授权。
2. [后台提取](../../../tonggan/traits/extract.py) 首先检查已存转写。没有可复用文本且本段确已授权时，把该段 WAV 交给[内置 SenseVoice](../../../tonggan/traits/offline.py)，超时 90 秒。后台不自动调用自配程序。`produce_traits` 的主动转写或解读要求本次 `authorized=true`，只交指定音频或文字。未配置解读服务时返回不可用。
3. [publish_transcript](../../../tonggan/traits/providers.py) 在同一事务写 `transcript` 族根特质（`method=transcription`）与 `transcript_terms` 派生词。每个派生词的 `derived_from` 指向根版本。模型和本人分别标 `model/child`。规则产物保留自己的生产者。
4. “车一开，窗上的光往后跑”中，依据“往后跑”产生“向后”“奔跑”“移动感”。保留原文 Unicode 码点半开区间。`NFKC`、大小写折叠与去空白只用于归并和反馈定位。单次文本提取最多 48 个不同候选，每个最多 8 条证据。短语、引号内容和比喻允许出现新词。否定按分句识别，不能把“没有在移动”提炼成肯定动作。规则有覆盖边界，原句仍可核对。

## T3 检索、纠正与失效

- `search_capture(query, include_full_text=false)` 在同一读取事务查当前原文和可见特质。只留公众号摘录时默认排除正文，明确查全文才扩大范围。`matching_targets` 支持有限照片问法和标签或维度子串，按目标 ID、版本汇合依据。输入“17:00的照片”可以匹配口述时间标签。上周拍摄、按能力过滤、排序和随机发现仍交 P3。
- 原句命中、标题相同或可见特质都可能独立命中同一个目标。纠正检查要查看具体 `traits` 和来源，不能只断言整张照片从所有查询消失。按条件取回时仍应复核版本和可读性。
- `respond_trait` 接收 `operation,trait={id,version},action,text?`。[反馈逻辑](../../../tonggan/traits/feedback.py) 再核对当前来源。同一归属和操作重试复用结果。否定跟随目标版本和规范化说法，重算或更换算法不得绕过。同词其他来源不受影响。
- `correct` 转写时在事务内重建根和派生词，保留原音、旧版本和纠正依据。改普通判断或 `add` 时可另建本人表达。`deny` 使被否定转写及其依赖退出默认召回。质疑测量转为 `dispute`，停止自动采用。`accept` 记录认可，单独收藏仍需明确动作。已纠正或否定过的转写不能被迟到的模型输出覆盖。

## T4、T5 从试搭到再收藏

按[情境联想条款](specs/contextual-associations/spec.md)操作。`observe_source` 可传长期目标或本次临时声音双标识。`examine` 可按意图提问，明确选区才在其范围内测量。可核实的局部读数可按输入和区域复用，主题与提示停留在当前会话。预览只给相对位置和依据。A2 接收时必须区分两种返回。长期目标从 `preview.spacing` 和 `preview.measurements` 读，临时声音从顶层 `spacing` 与 `observations` 读，详见 [observe.py](../../../tonggan/traits/observe.py)。两种结果都不代表已写作品。

| 动作 | 生命周期与结果 | 失效时谁继续 |
| --- | --- | --- |
| `mix_sources` | 至少两个不同且获准的长期 ID。`together` 只并置。用户要提示时才用 `similar/contrast/transfer/imagine` | 无明显关系允许没有提示。保留 `previous + locked` 换搭档，锁定或来源检查失败时保留有效的旧组合，成功后旧组合失效 |
| 临时意见或组合 | [TraitSession](../../../tonggan/traits/session.py) 以票据保留 30 分钟，最多 100 项。`close_mix` 主动结束 | 过期、跨进程或被替换后重选。关闭和忽略不计否定或采用 |
| `keep_association` | [retain](../../../tonggan/traits/associations.py) 要求 `confirmed=true`、有效 `mix_id` 和 `operation`，复核目标版本与当前证据。保存新表达、直接父来源、提出者、改写者与独立收藏 | 来源变动先重新查看。相同操作只有在原 `mix_id` 仍有效且来源可访问时才能重放。票据已失效先查长期记录，不能重建搭配当重试。新会话用返回的 `record` 再搭配，原提议不会因改写另存一份 |

## 迁移与回退

在库副本上核对旧引用和授权，按[运行手册](../../../docs/p2-traits.md)执行按需补算。`--backfill` 可处理缺项、流水线升级和失败重试，不能凭此授权旧录音。需退回原文检索时停止工作进程、以 `TONGGAN_TRAITS=0` 重启相关宿主。保留原件、表达、反馈历史与已收藏联想。复查启用前后同一 ID，还原后检查否定记录和旧任务未覆盖纠正。

复查材料包括 [Python 场景](../../../tests/test_traits.py)、[MCP 两会话](../../../experiments/beat-picker/sound/traits.test.mjs)、[桌面纠正](../../../experiments/beat-picker/capture/capture.test.mjs)、[移动模拟](../../../mobile/tests/phone.test.mjs)和[原始结果](result.md)。
