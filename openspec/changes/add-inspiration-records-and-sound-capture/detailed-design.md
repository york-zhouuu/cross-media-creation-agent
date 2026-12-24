# 统一记录与声音交接 · 从 3.42 秒回到原话

[概要设计](design.md) · [影响分析](impact.md) · [任务](tasks.md) · [审阅](review.md)

## 一次正常操作

孩子打开“收藏选段”，拉到鼓点甲 3.42–9.00 秒，试听后收下。另选重叠的 1.00–4.50 秒。只给第一段先后加两句，再把第二句话单独收藏并取消。关掉会话后先听第二段，再打开第一段。应分别听到 3500 和 5580 毫秒，只有第一段能看到两句，原声只需存一份。换成“用这一段”时只在当前创作内取用。

## R1 保存与版本

按[统一记录条款](specs/inspiration-records/spec.md)核对 [Library](../../../tonggan/records.py)。宿主绑定目录和 `owner`，调用方提供动作及目标，不能在工具参数中指定别人的库。数据库为 `records.sqlite3`。

| 对象 | 标识、版本和单位 | 写入与读回 | 更正、失效和恢复 |
| --- | --- | --- | --- |
| `originals` | 同一归属下按内容摘要存 BLOB | `_file` 写后校验，`content` 按固定引用读回 | 同名不同字节不能串用。缺失、损坏或无权时不替换为相似文件 |
| `revisions` | `owner,id,version` 唯一，`kind` 区分对象。`created_at` 保留，`updated_at` 随修订 | `_put` 追加。`current_records` 展示最新版本，按指定版本可核对历史 | 编辑基于打开时版本，冲突提示刷新。新版本不覆盖旧回执 |
| `asset` | 原件、链接或文字。保留来源、标题、可选 `captured_at/location` | 可只收整体。手机 `collected_at` 另存为带时区的收下时间 | 原拍摄时间、手机收下、电脑入库分开。没有证据的字段留空 |
| `span` | `asset={id,version}`，单点 `at_ms` 或半开区间 `[start_ms,end_ms)`，也可为图片矩形或文字定位 | `span` 另存得新 ID，`move` 基于现有范围追加版本 | 重叠允许，越界拒绝，旧选择仍按原版本核对 |
| `expression` | 作者、文字或语音、带角色的 `sources[]`，可以独立存在 | R3、M3 或 T5 写。照片口述另含可选快门与本段许可 | 改错沿用表达 ID，新增另起 ID。补关联保留建立时间 |
| `favorites` | 每个归属和目标独立的 `active/version/changed_at` | `favorite` 核对 `expected`，`favorites` 只列有效且可见的目标 | 取消只改关系，不删记录，不触发音频重算 |
| `operations` | `owner,operation` 唯一，保存动作与输入指纹和结果 | 只在识别为同一次操作时重放原回执 | 新意图用新键。复用键但改输入报冲突，不能假装第二次也已成功 |

**提交时序。** `Library.save → _save` 在 `BEGIN IMMEDIATE` 后先查回执，再检查新请求的 `checks`，执行动作并记回执。失败回滚，`Conflict` 或 `SaveFailed` 可带本次草稿，保留输入供核对。`bundle` 经 [collect](../../../tonggan/capture.py) 一次写原件、范围、点评和可选手机到达记录。主目标由 `note_index` 等输入决定，回传 `id/version, asset, items[], notes[]`。启用特质时，同一事务给未撤回的 `asset/span/expression` 登记 T1。分析失败不撤销入库。M3 在提交后复读通过才回手机。

## R2 从选择到回听

[声音规格](specs/sound-capture/spec.md)对应 [SoundSession](../../../tonggan/sound.py) 与 [MCP 服务](../../../experiments/beat-picker/sound/server.mjs)。每次打开得到 `request_id + selection_id`，作用域为当前服务进程，期限 30 分钟。可交付明确指定的文件、样例名或已有引用。页面暂存声音不会直接进入个人库。

| 意图与页面 | 允许的确认动作 | 给第一位使用者的结果 |
| --- | --- | --- |
| `collect` 收藏，`record` 录新声音 | `whole` 或 `span` | 保存整体返回原件引用。保存片段还返回固定原件和范围，另选时保留前一段 |
| `create` 创作 | `use` 或主动选 `span` | `use` 只返回 `temporary=true` 及范围。T4 在请求有效时观察，`close_sound` 结束后不可取 |
| `comment` 给已选目标追加 | `text` 或 `voice` | 新表达指向原件或具体范围。语音可回听，未因此得到本段自动转写许可 |
| `listen` 回听 | 只读 | `sound_audio` 取授权字节，应用目标范围。单个时间点用于定位，不构造零长片段 |

- 文件页可接受 8 MiB 以内的受支持 PCM WAV。可解码的 MP3、M4A 另限 170 秒，浏览器先告知并转换，试听、定位、入库取同一 WAV 副本。原压缩文件仍在用户设备。检查[录音与转换](../../../experiments/beat-picker/sound/recorder.mjs)和[波形页](../../../experiments/beat-picker/sound/view.mjs)。
- 录音前先展示用途。孩子启动后申请设备，停止后试听、重录或放弃。拒麦可换文件或给当前对象写一句。中断时保留已能回放的部分供用户确认，未确认的试录不能入库。
- `confirm_sound` 核对意图、来源、范围和版本。保存使用 `selection/<selection_id>`。重复同一动作返回同一结果，改动作须重开。`read_sound_result` 按双标识取 `pending/cancelled/confirmed`。过期或跨进程请求须重选，重开后用长期引用回看已保存结果。
- 明确收藏指定整份、加文字和修改收藏可走 `manage_sound`。多个候选先返回选择。自动化直接调用工具仅证明接口与页面交接，不能据此判断每轮自然语言都会选对工具。

## R3 消费、反馈与再次使用

| 孩子要做的事 | 调用与写入边界 | 下游如何证明真的用了 |
| --- | --- | --- |
| 想起一段声音 | `read_library(spans)` 找每个范围，`record` 核对原件与版本 | 用 `open_sound(listen)` 按该引用试听，不能按同名文件替换 |
| 追到一句话 | `expressions` 按具体目标读历次表达，`favorites(kind=expression)` 单独列收藏 | 两处同一表达只算一份。来源失效时仍显示可读原话与缺失说明 |
| 先有想法，之后补来源 | 记录层 `express/supplement/correct`。界面的 `remember_text` 走文字素材 `bundle` | 自写文字资产与表达引用按实际类型读取。底层支持的修订动作不等于已有同名 MCP 按钮 |
| 找回照片口述或组合 | `open_capture` 按目标重开，T2 从表达提取，T5 将新联想写成多来源表达 | 口述仍可回听，`search_capture` 给原图或区域。新联想能作为独立输入，不能当作作品引用 |

**复现点评版本差异。** 从自写文字“一扇窗”开始，关联一条“光往后跑”的表达，再对同一表达执行 `correct` 改成“灯真的没有在移动”。`expressions` 读取当前的 v2，固定旧表达引用仍读到 v1，素材本身仍为 v1。T3 不再因旧句命中“移动感”。A4 需要单独记录当时用到的表达版本。

## R4 外链、旧库与回退

只有 QQ 音乐分享链接时保留出处、可选标题、标记和表达。手机收件固定按未核实处理。桌面验证、链接失效与后补音频按[原变更](../capture-qq-music-links/proposal.md)执行。没有获准可读的本地声音不提供波形或自动节奏。后来取得音轨须试听、确认版本并校准位置，取消不影响原链接。

[旧库转换](../../../tonggan/migrate.py)从 `schema=1` 的 `library.json` 副本读入副本之外的新目录。检查 `legacy` 和 `migration_report` 的 `mapping/review/skipped_tasks`。逐版抽查片段、点评和旧关系，不将改稿次数推断成多次发言。任务跳过，保留旧目录给 A4 核对。未核实前不切换宿主。出现差异暂停新写入、分开保留新旧记录，恢复原目录配置，按操作回执核对增量。本次文档迁移没有运行个人库迁移。

复查用 [17 个记录场景](p1-1-result.md)、[选段联调](../connect-codex-sound-picker/result.md)、[记录测试](../../../tests/test_records.py)、[旧库测试](../../../tests/test_migrate.py)和[端到端选段](../../../experiments/beat-picker/sound/page.test.mjs)。
