# P1.5 手机采集与电脑接收

**手机只需扫码配对一次。** 电脑关着时，手机也可以收下素材。手机和中转服务都不需要访问电脑的端口。电脑的接收程序主动取件，Codex 从同一份本机库打开原件和标记。

[联合验收](../openspec/changes/pair-mobile-capture-relay/result.md) · [中转部署说明](deploy/README.md) · [提案](../openspec/changes/pair-mobile-capture-relay/proposal.md) · [设计](../openspec/changes/pair-mobile-capture-relay/design.md)

## 手机能做什么

| 操作 | 手机端保留的内容 | 电脑接收后 |
| --- | --- | --- |
| 拍一张、拍照说一句、相册选图 | 照片原件、可选矩形圈选、语音、快门时刻、地点或出处 | 打开指定区域，回听原话。每段单独勾选后，电脑离线转写并建立可查线索 |
| 录一段、选本地音频 | 录音或文件、可选起止毫秒、文字点评 | 用声音页回听整份或精确选段 |
| 记一句 | 自写原文、可选划选和点评 | 按关键词或标识找回原文 |
| 收链接 | QQ 音乐原链接、时间点，或公众号链接、粘贴原文与摘录 | QQ 曲目保留未核实状态，到电脑复查或补音频 |
| 选 PDF | 整份 PDF，可选页码和手录摘句 | 在电脑按页预览、提取和划选 |

首版沿用 PNG、JPEG、WebP、16 位 PCM WAV 和 PDF。图片或 PDF 单份不超过 16 MiB，WAV 与附加录音各不超过 8 MiB。浏览器支持解码时，MP3、M4A 可在本机转为 24 kHz 单声道 WAV 副本后收下，限 170 秒和 8 MiB，原压缩文件仍在设备上。主动录音单次最长两分钟。手机选段可输入秒数，精细波形和 PDF 逐页选字仍在电脑。地点仅手填。

## 电脑准备

从仓库根目录操作，需 Node.js 24 或更高版本、Python 3.11 或更高版本、npm。PDF 接收需要 Poppler。桌面查询还需要 Codex CLI 和现有 MCP 服务的依赖。

```sh
(cd experiments/beat-picker && npm ci && npm run build)
cd mobile
npm ci
npm run package:relay
export PYTHON_BIN="$(command -v python3.11 || command -v python3)"
export TONGGAN_LIBRARY="$HOME/.tonggan/demo"
```

这里与桌面操作页共用演练库。要试“拍照说一句”，先在仓库根目录运行 `python3.11 scripts/setup-voice.py`，再按[逐段授权与回听](../docs/p2-traits.md#拍照说一句)操作。正式接入时与 Codex 使用同一路径，不要在同一个库重复初始化。已配置的库会拒绝覆盖。

## 配对和同步

1. 电脑执行 `node desk.mjs init https://phone.example.com`。将示例替换为自己的独立 HTTPS 来源。仅将输出的 READER_HASH 配置到中转。电脑接收凭据和设备密钥留在指定库的 .mobile 目录。本机测试可使用 `http://127.0.0.1:17860`，它只适合同机浏览器。
2. 服务器只需接收 `build/tonggan-relay.tar.gz`。解压后按[部署说明](deploy/README.md)启动。该包已含网页产物，无需在服务端安装 npm 依赖。未部署时没有可跨设备访问的地址。
3. 电脑执行 `node desk.mjs pair`，在电脑本地打开输出路径中的 PNG。手机用系统相机扫码，核对设备编号开头，再点“确认配对”。二维码含配对密钥，仅限本人查看，10 分钟内有效。完成配对后可将页面添加到主屏幕，在实际使用的浏览器或主屏幕应用内确认配对状态。扫码不会发起拍照或录音授权。
4. 电脑执行 `node desk.mjs watch`。保持该进程运行，它每 15 秒检查一次，与 Codex 客户端独立。也可通过 `node desk.mjs sync` 只接收一次。当前版本不自动安装开机启动项。电脑休眠或退出进程后，手机仍可向独立中转投递。
5. 手机首次在线打开完成缓存后，可以离线重新进入。点“存草稿”只保留在当前手机，可继续补写点评。“收下”会固定本次提交，联网后在前台重试。页面再次打开或点“刷新进度”会继续上传和核对回执。不要在电脑收到前清空网站数据。
6. `node desk.mjs devices` 可查配对状态。接收程序或设备查询会清理已使用和已过期的二维码文件。手机“断开本机”仅清理本浏览器的配对状态。电脑执行 `node desk.mjs revoke 设备编号 --discard-pending` 才会使原手机授权失效，同时清除该设备的中转记录。撤销前先核对待收内容。已入电脑库的收藏不变。

| 页面状态 | 用户可以据此判断 |
| --- | --- |
| 仅草稿 | 手机已有副本，还没选择发送 |
| 已暂存手机 / 上传中 | 本机已写入，尚未核实中转接收 |
| 等待电脑取回 | 中转已持有密文，电脑还没确认 |
| 待处理 | 电脑校验或导入未完成，手机仍保留副本。页码越界时点“修正页码”，可查看总页数、保留手录和点评，改好用新编号发送。其他故障先检查电脑密钥、磁盘空间、格式和 PDF 支持再重试 |
| 电脑已收 | 已核实电脑回执，手机移除完整待传内容，保留最近 20 条已收摘要 |

## Codex 取回

桌面沿用 [tonggan_sound 服务](../experiments/beat-picker/sound/README.md)，重启工具进程后才能发现新增的 `recent_mobile`。请确保接收服务与该 MCP 进程绑定相同的 TONGGAN_LIBRARY。以下命令从 mobile 目录启动带临时配置的新会话。

```sh
codex -c "mcp_servers.tonggan_sound.command=\"$(command -v node)\"" \
  -c "mcp_servers.tonggan_sound.args=[\"$PWD/../experiments/beat-picker/sound/server.mjs\",\"$TONGGAN_LIBRARY\",\"$PYTHON_BIN\"]"
```

试着说“找出我最近用手机收下的画面，打开蓝窗那张，给我看看我说过什么”。工具先按手机提交时间列出电脑已入库的项目，记录收到时间、原件和目标标识。标题不明确时可按原话搜索，按目标读回详细内容。手机的临时请求和授权信息不参与创作。

页码修正需要手机页面、中转和电脑接收程序一起更新。电脑把页数和错误原因放在加密的退回通知中，中转不读取内容。手机核对后保留本地文件，取消编辑仍可继续。重新提交时沿用原采集时间，用新编号替换待处理项。新记录收到有效入库回执后，手机才清理保留的原副本。

## 保存与恢复

- 浏览器本地使用 IndexedDB，私密浏览、清理网站数据或系统回收存储可能丢失草稿、配对和未交付副本。首版不承诺关页后后台上传。手机密钥与本地密文在同一浏览器来源，不能防止已解锁设备上的访问。
- 电脑长期保留 `records.sqlite3`。定期备份库和 .mobile 目录，限制备份访问。先停止写入再复制，或使用 SQLite 备份接口。恢复到相同绝对路径后可重试未确认条目。丢失密钥时不能从中转单独恢复内容。
- 中转逻辑上在确认后移除密文，待收上限 7 天，回执上限 30 天。手机有完整副本时再次联网会沿用原编号重投。服务仅信任一份电脑接收凭据。部署方仍能影响发布到手机的网页代码。生产使用前应审查域名、日志、访问控制、备份与设备策略。
- 停用前先处理待收内容，停止 watch，撤销设备，停止中转并保留需要的备份。系统没有改写旧版收藏。

## 自动化回归

在 mobile 目录设置本机 Playwright、Chrome 路径后执行 `npm test`。测试需 OpenSSL、tar、Poppler、Codex CLI 和已构建的桌面 MCP 服务。自动化使用独立临时库、回环地址与虚拟相机、虚拟麦克风，不读取个人收藏。

```sh
export PLAYWRIGHT_PATH=/path/to/node_modules/playwright
export BROWSER_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
npm test
```
