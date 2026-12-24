# 在 Codex 里留下曲目、图片和文字

通感按请求打开对应操作页。每个页面只负责一件事，不需要独立首页。和[声音选段](../sound/README.md)指向同一个 P1.1 本机库时，可以在新会话按正式标识找回内容。

## 如何使用

在仓库根目录执行。建议 Python 3.11、Node.js 24 以上和 Codex CLI。需要离线转写时，先按[拍照说一句](../../../docs/p2-traits.md#拍照说一句)安装本机模型。PDF 功能用本机 Poppler 的 `pdfinfo`、`pdftoppm`、`pdftotext`。其他入口不依赖这三条命令。

```sh
cd experiments/beat-picker
npm ci
npm run build
export PYTHON_BIN="$(command -v python3.11 || command -v python3)"
export TONGGAN_LIBRARY="$HOME/.tonggan/demo"
TONGGAN_MODE=image npm run sound
```

用本机浏览器或 Codex 内置浏览器打开终端输出的完整地址。Ctrl+C 结束宿主，已保存的记录留在指定目录。把 `TONGGAN_MODE` 换成下表的值即可换入口。用 `TONGGAN_TARGET='{"id":"已保存的标识","version":1}'` 可直接回到指定版本。临时请求在原会话有效，不当作跨会话收藏。

| 入口 | 在操作页可以做什么 | 再次打开 |
| --- | --- | --- |
| `qq` | 粘贴单曲或分享链接，点检查，选填标题、0:38、文字或语音。无法验证时可以主动保留未核实出处 | 查看原链接和时间点，重新检查，或选择获准使用的本地 WAV 或从短 MP3、M4A 转换的 WAV 副本。试听后核对版本和本地位置，再确认关联 |
| `image` | 选 PNG、JPEG 或 WebP。也可以只拍照或边说边拍。用手指或鼠标框出一个或多个矩形，在下拉框选择点评对象 | 显示原图和已存区域，突出当前区域。可新增框选或补一句。点击快门时间从录音的对应位置回听。勾选离线转写后还可查看线索、纠正转写或重试 |
| `text` | 写下自己的文字。可直接收全文，或选中文字后点“留下选中的字” | 回到原文和选区 |
| `pdf` | 选文件、翻页，在原页下的提取文本中划选。扫描页可手录，点“加入手录摘句” | 打开保存的原 PDF，回到摘录页。手录单独注明 |
| `article` | 粘贴公众号文章链接、可选标题和原文，可多处划选 | 原文、摘录和自己的话分开，可以回到原文章 |

图片和 PDF 单份上限 16 MiB。附加 WAV 不超过 8 MiB。图片、PDF 和语音由本地工具处理。检查 QQ 出处时只请求指定的曲目页及允许的跳转，不请求登录态或音轨。微信文章由用户粘贴，不自动采集。打开外部页面仍需使用者具备对应平台权限。

## 工具交接

沿用 [Codex 启动方式](../sound/README.md#在-codex-会话中使用)，使用相同的 `tonggan_sound` 服务，避免出现两套库。以下能力均由该服务提供。

- 明确想留一句原话时可直接调用 `remember_text`，为一次动作生成唯一 operation，重试保持一致。
- `open_capture` 接收 mode 和可选的 target。页面用 `capture_action` 读取授权文件、预览、确认或取消。Codex 用 `capture_result` 和初次打开时的 request_id 核实结果。
- 回执中的 record 包含主要目标 ID、版本以及同次保存的所有区域或摘句。用 `read_library` 的 spans 或 expressions 查看范围和原话。外链后补音轨的两侧保留 alignments，可用 `open_sound` 的 listen 按已校准位置播放。
- 新会话通过 `search_capture` 的 query 查原文、标题、时间点下的文字或地点，再把命中的 mode 和 target 传给 `open_capture`。这是文字匹配，P2 和 P3 再处理特质与语义发现。

## 统一测试

延续上一节目录，使用本机安装的 Playwright 模块和 Chrome，按实际安装位置设置路径。`TEST_QQ=1` 会访问公开示例曲目页，`TEST_CODEX=1` 会运行旧选段实验的 Codex 回归，需要本机已有 `tonggan_music`。新操作页的配置由测试进程临时提供。

```sh
export PLAYWRIGHT_PATH=/path/to/node_modules/playwright
export BROWSER_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
export TEST_QQ=1 TEST_CODEX=1
npm run test:p1
cd ../..
python3 -m unittest discover -s tests -v
OPENSPEC_TELEMETRY=0 openspec validate --all --strict --no-interactive
```

[联合验收记录](../../../docs/p1-collection-results.md)区分实际工具调用、模拟设备和待真机确认的范围。
