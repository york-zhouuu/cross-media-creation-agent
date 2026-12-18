# 通感 · MCP Apps 音乐选段实验

**需要正式收藏和跨会话取回时，请用 [P1.2 声音操作页](sound/README.md)。** 下文保留早期实验的复现流程。两个入口使用独立工具名和存储。

2026 年 12 月 17 日。验证两件事：界面能否在当前客户端内操作，确认后的区间能否经 Codex 工具准确读回。

## 当前证据

- 选段界面用官方 MCP Apps 的 App SDK 编写。两条 WAV 来自 [P0 的本地素材包](../../examples/star-rhythm/library.json)，音频和波形随组件打包。点试听只播放选段，切换或拖动不会保存。起止输入以秒为单位，服务端记录半开区间毫秒。
- 本机 Codex App Server 能发现三个工具，并从 `ui://tonggan/rhythm-picker-v1.html` 取得 `text/html;profile=mcp-app` 资源。服务声明首选行内显示。
- 侧栏验证使用 **Codex 的内置浏览器 + 本地 AppBridge 宿主**。宿主通过 Codex App Server 读取同一组件，接收组件的 `tools/call`，然后经 Codex 调用保存和读回工具，比较选段 ID。页面不直接写结果文件。本机只监听回环地址。
- **原生对话卡片仍需单独验证。** 当前已打开的聊天未载入新增 MCP 工具。CLI 的 `enable_mcp_apps` 在本机显示为开发中且默认关闭。开启临时 CLI 选项可检查资源，不代表桌面端已经显示原生组件。
- 确认后持久记录保存在 `~/.tonggan/beat-picker/selection.json`，同一系统用户的多个会话共享最近一次确认。核对 `selection_id` 和 `saved_at`，避免误用旧选择。此实验不保存聊天内容，不调用 Ardot。实际产品需按用户和任务隔离选择。
- 组件在宿主声明支持时尝试 `updateModelContext`。已验证的是工具能取回结果。自动唤醒模型或让原对话自动收到消息没有得到验证。

## 打开与复现

使用 Node.js 20 或以上和本机 Codex CLI。在本目录执行。已注册的机器可以直接运行 `npm run preview`。

```sh
npm ci
npm run build
codex mcp add tonggan_music -- "$(command -v node)" "$PWD/server.mjs"
node probe.mjs
npm run preview
```

打开 [本地选段页](http://127.0.0.1:17432/)。换到鼓点乙，调整起止时间，试听后点击“确认选段”。另一个终端执行 `node probe.mjs --read`，应看到与页面一致的 ID、版本、毫秒和声响数量。换回甲不点确认，再读时应仍然是乙。

新会话可用“请调用 tonggan_music 的 open_beat_picker 打开音乐选段页”测试原生渲染。检查是否在没有本地预览 URL 的情况下直接出现可操作的卡片。确认后另起一条消息让 Codex 调用 `read_beat_selection`。能读到资源地址、工具元数据、文本结果本身都不能证明原生画面已出现。

## 自动测试

```sh
npm test
TEST_CODEX=1 npm test
```

服务端测试、Codex 跨会话测试使用各自的临时目录。浏览器测试须在独立测试端口运行。以下两个命令分别在两个终端执行，第二个需要本机 Playwright 与 Chrome。不要把测试指向个人选段库。

```sh
TONGGAN_PORT=17433 TONGGAN_TEST_DIR="$(mktemp -d)" node preview.mjs
PLAYWRIGHT_PATH=/path/to/playwright BROWSER_PATH=/path/to/Chrome node tests/page.cjs
```

测试中确认甲 1.00–9.00 秒得到 6 次声响，乙 1.25–6.25 秒得到 4 次。刷新能恢复乙，越界选段会被拒绝。

停止预览进程不会删除选择。结束实验后可用 `codex mcp remove tonggan_music` 移除本机注册。仓库中不包含用户配置和个人选择。移动项目路径或切换到不含实验文件的 Git 分支前，请先移除或重新定位本地注册。

参考 [OpenAI 插件 UI](https://developers.openai.com/plugins/build/chatgpt-ui)、[MCP Apps 桥接协议](https://apps.extensions.modelcontextprotocol.io/api/documents/Overview.html) 和 [Codex App Server](https://developers.openai.com/codex/app-server/)。
