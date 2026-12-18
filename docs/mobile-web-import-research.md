# 通感移动网页导入方案调研

**建议以响应式移动网页作为通感的主导入端，优先支持 iPhone Safari 和 Android Chrome。** 孩子可以打开链接或扫码进入，同一套 Web 应用可以继续承接电脑上的灵感库和画布。现有七种来源都可以用网页实现各自的导入流程。需要提前验证的有两件事：现场按快门时语音是否连续，以及手机收下的原素材怎样可靠地回到电脑上的作品。

调研日期为 2026 年 12 月 7 日。平台判断依据浏览器文档和项目现有规格，设备表现以文末的真机验收为准。 [项目设计](../openspec/changes/add-cross-media-creation-prototype/design.md) · [灵感库规格](../openspec/changes/add-cross-media-creation-prototype/specs/inspiration-library/spec.md)

## 1. 移动网页灵活在哪里

| 使用场景 | 建议形态 | 对开发的影响 |
| --- | --- | --- |
| 看展时临时打开，拍下作品和当时的感想 | 手机浏览器直接打开 HTTPS 网页，可在展览材料上放入口二维码 | 同一链接可更新界面和交互。直接用 Safari、Chrome 做采集验收。微信内打开时需单独验证，可提供复制链接后在浏览器打开的路径。 [网页采集权限](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) |
| 回家用电脑找回灵感继续画 | 网页在手机侧提供采集，在电脑侧展开素材库与画布 | 两端可用同一套灵感记录和权限。选素材的界面适配设备，保存与取用的接口一致。跨设备取回需要共享存储。 |
| 经常收集，想让入口常驻 | 在普通网页成熟后评估加到主屏幕 | iPhone 可以把网页加到主屏幕。主屏幕打开、直接从 Safari 打开和从微信打开，各自验证登录、缓存和相机麦克风行为。WebKit 的主屏幕应用与 Safari 网页隔离本地存储，使用共享库可读取同一批已同步的素材。 [Apple 主屏幕网页应用](https://support.apple.com/guide/iphone/open-as-web-app-iphea86e5236/27/ios/27) · [WebKit 存储隔离](https://webkit.org/tracking-prevention/) |
| 在 QQ 音乐或其他 App 里点「分享」，直接把内容交给通感 | 网页先承接复制链接。系统分享入口再按平台评估 | Android Chrome 的已安装 PWA 可用 Web Share Target 接收分享，iPhone Safari 当前没有相应支持。若跨平台一键分享成为核心场景，评估原生 App 的系统分享能力，并验证来源 App 实际交出的内容。 [Chrome 分享接收](https://developer.chrome.com/docs/capabilities/web-apis/web-share-target) · [浏览器支持表](https://web-platform-dx.github.io/web-features-explorer/features/app-share-targets/) · [Apple 分享扩展](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/Share.html) · [Android 接收分享](https://developer.android.com/develop/ui/compose/sharing/receive) |

微信小程序适合在微信内频繁回访。它能选择相册图片、拍照和录音，通用文件选择接口面向微信会话。对于通感现有的手机本地音频、PDF 以及桌面创作，网页是覆盖更广的主入口。小程序以后也可以接入同一套素材保存接口。 [微信小程序文件选择](https://www-sg.tencentcloud.com/zh/document/product/1219/57745) · [微信小程序相机与录音](https://www.tencentcloud.com/zh/document/product/1219/57958)

## 2. 七种来源怎样落到网页

沿用「选择素材 → 预览或定位片段 → 可选点评 → 收下」的流程。看展时可以给「拍照说一句」一个直接入口。文件选择、试听、选页和录音分别实现，再交给同一套保存逻辑。

| 来源 | 网页实现 | 收下后的验收 |
| --- | --- | --- |
| 本地音频 | 用系统文件选择器选音频，用网页播放器试听并设起止。保留原文件，选段保存为时间范围，后续可重新调整。 | 重开后能试听同一段。用从目标手机实际可选到的 MP3、M4A、WAV 样例验证，记录能选取和能解码的范围。 |
| QQ 音乐 | 粘贴曲目分享链接，可补曲名、时间点和听感。列表展示来源和点评。 | 保存的链接能尝试打开或复制。用真实分享样例确认短链接是否能回到原曲。链接条目提供听感和出处，可读的原音频另从本地音频导入。 |
| 写一句 | 用普通输入框或粘贴录入。孩子确认后独立保存一条文字灵感。 | 重开能看到原句，并能单独按 ID 取用。 |
| PDF 摘录 | 从手机文件选择 PDF。用 PDF.js 预览、选页，有文字层时选取文字，扫描页允许边看边手动录入。 | 原 PDF、页码和摘录一起保存。分别用有文字层和扫描版的文档验证能回到原页。加密、损坏或超出支持范围时给可理解的提示。 |
| 公众号文章 | 粘贴分享链接和要留下的原文，个人感想另填。 | 回看能区分原文、个人点评和出处。用实际从微信复制的链接验证打开和复制到微信的路径。 |
| 看展拍照 | 优先做页内取景和连续录音。保留同页「只拍照」及从相册选图的路径。 | 同一条记录能回看照片、回听语音，取色时能取到实际图片。中断之后界面如实显示当前已经留下的内容。 |
| 线上截图 | 从相册选截图，预览后可选填视频或文章链接、时间点和点评。 | 同一张图能回看和取色，保存过的出处可取回。用不同手机实际生成的截图检查方向和清晰度。 |

文件输入的 `accept` 只帮助选择。保存前仍需按实际文件检查能否读取、预览以及大小是否在产品设定的范围内。QQ 音乐和公众号条目先使用用户提供的链接与摘录，打开来源和获取内容分开验收。PDF 页码建议保存为从 1 开始的文档页序号，回看直接定位到该页。 [网页文件选择和校验](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/file) · [音频定位与播放](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Audio_and_video_delivery) · [PDF.js 页面文字接口](https://mozilla.github.io/pdf.js/api/draft/module-pdfjsLib-PDFPageProxy.html) · [PDF.js 页码跳转](https://github.com/mozilla/pdf.js/wiki/Viewer-options)

## 3. 「拍照说一句」先验证什么

建议在前台同一页同时采集相机和麦克风。画面用于取景，音轨单独录制。孩子按快门时，从当前预览读一帧生成照片，录音继续。孩子点「完成」后先结束录音并取得最终文件，再展示照片和回听入口。返回、取消或完成后释放设备。 [MDN 媒体采集](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) · [MDN 视频帧抓拍](https://developer.mozilla.org/en-US/docs/Web/API/Media_Capture_and_Streams_API/Taking_still_photos) · [MDN 录音结束事件](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/dataavailable_event)

- **权限和退出。** 孩子点选采集方式后再申请相应权限。麦克风拒绝时仍可选「只拍照」。取景不可用时能从相册选图。切后台、来电、锁屏和再次进入分别验证。已拍照片尽早写入本机草稿，录音中断时保留照片和能完整回放的内容。 [MDN 媒体轨道状态](https://developer.mozilla.org/en-US/docs/Web/API/MediaStreamTrack) · [MDN 页面可见性](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API)
- **实际文件和时间点。** 用 `MediaRecorder.isTypeSupported()` 选择候选格式，保存浏览器实际产出的 MIME 类型。Safari 18.4 已增加 WebM/Opus 录制支持，仍需验证目标设备的录制和跨端回放。快门位置按本次采集经过的时间记录，并与实际回听核对。录音分片回调会延后，用回调次数乘分片时长会得到不可靠的时间。 [MDN 格式探测](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/isTypeSupported_static) · [WebKit Safari 18.4](https://webkit.org/blog/16574/webkit-features-in-safari-18-4/) · [MDN 分片计时限制](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/dataavailable_event)
- **抓拍质量。** 用视频的实际像素尺寸抓帧。前置、后置、竖屏、横屏和室内弱光分别检查照片方向与画面范围。看展时拍一张有文字和细节的作品，确认照片能当参考图并能正常取色。 [MDN 抓拍尺寸](https://developer.mozilla.org/en-US/docs/Web/API/Media_Capture_and_Streams_API/Taking_still_photos) · [MDN 图片文件生成](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/toBlob)

现有规格的录音中断场景支持保留照片、单独保存或重新拍。若真机上连续录音不稳定，可以提议增加「拍完补说一句」，并保留照片与点评属于同一条记录的要求。事后补说和现场连续录音各自验收。 [录音中断规格](../openspec/changes/add-cross-media-creation-prototype/specs/inspiration-library/spec.md#scenario-拍完照片后录音中断)

## 4. 导入模块怎样和存储一起开发

现有 OpenSpec 以同设备、同浏览器恢复为起点。建议导入先定义稳定的保存接口。使用本机存储的阶段就能完成同浏览器验收。如果正式项目把「展厅里用手机收，回家在电脑上画」作为主路径，把共享存储排进导入与存储的第一轮联调。 [项目存储设计](../openspec/changes/add-cross-media-creation-prototype/design.md#灵感库四个模块的交接)

| 模块 | 交接内容 | 验收示例 |
| --- | --- | --- |
| 导入 | 一次提交对应一个可重试的标识。交出类型、来源、原文件或链接、片段、个人点评和已有的发生时间。 | 把同一份照片和语音交给存储，多点一次「收下」仍是一条灵感。 |
| 存储 | 返回稳定灵感 ID、素材版本和可取用状态。照片和语音分别保存，关联到同一条记录。采用共享存储时，以当前账号的权限读取原文件和记录。 | 照片传完、音频失败时保留草稿。补传成功后用同一 ID 读到照片和声音。重试后列表只有一条。 |
| 标签与召回 | 用相同的灵感 ID 和素材版本读已保存内容。标签生产可以晚于入库完成。 | 新记录收下后可以凭原句或点评取用。补充点评后，按同一 ID 读到新的素材版本。 |
| 创作入口与画布 | 按 ID 取用素材。作品保存所用的片段和出处。 | 同账号在电脑打开作品后，能回看手机入库的照片和语音。 |

弱网时先把草稿和未完成的文件保存在 IndexedDB。界面明确显示「已暂存到这台手机」「上传中」或「已同步」。恢复联网并回到页面后可继续重试。浏览器存储有配额，也可能被清理。后台同步 API 的支持有限，关闭网页后的自动上传不宜作为跨平台交付承诺。 [WebKit 存储策略](https://webkit.org/blog/14403/updates-to-storage-policy/) · [MDN Background Sync](https://developer.mozilla.org/en-US/docs/Web/API/Background_Synchronization_API)

并行开发可以从一份共享样例开始。样例覆盖七种来源，至少包含一条照片与录音、一条实际音频文件、一条只有外链与听感、一份有文字层的 PDF 和一份扫描 PDF。导入和存储先联调输出，标签、召回和画布可以先消费这组样例。相邻模块接通后逐批合并，参赛演示仍用孩子亲手完成一件作品验收。 [现有任务 1.1 和 4.1](../openspec/changes/add-cross-media-creation-prototype/tasks.md)

## 5. 真机验收与发布范围

首轮以实际目标孩子会使用的 iPhone Safari 和 Android Chrome 为基线。若获取入口放在微信，再各测一次微信内置浏览器。若提供主屏幕安装，再测安装前后能否看到同一账号下已同步的素材。记录设备、系统和浏览器版本、进入方式、授权状态、录制格式和结果。

| 场景 | 通过标准 | 对决策的影响 |
| --- | --- | --- |
| 边说边拍 | 孩子说「我喜欢这扇蓝窗」，在句中按快门。照片可预览，录音能完整回放快门前后，快门标记能指到对应位置。同一浏览器重开仍能看图、听音。 | 通过后把「边拍边说」作为该设备上可发布的入口。 |
| 权限拒绝和中断 | 拒绝麦克风仍可拍照。拒绝相机可选相册。按快门后锁屏、切后台或接来电，回到页面仍能处理已拍照片，界面准确提示录音现状。 | 决定入口的恢复方式和可用范围。 |
| 七种来源各走一遍 | 设备能完成选取、预览、保存和重开。音频回到同一段，PDF 回到同一页，外链来源能打开或复制，截图取色时能读到原图。 | 确认支持的格式、外链回退和设备范围。 |
| 弱网与重复保存 | 断网拍摄或上传中断后，能看到本机草稿或明确的保存失败提示。恢复后重试，库里只出现一条素材，关联文件完整。 | 确认暂存、重试和正式入库的边界。 |
| 手机收下，电脑取用 | 若纳入这一版，同账号电脑端可打开同一 ID 的条目并回听、取色和读取出处。 | 确认共享存储已进入正式交付范围。 |

开发上可以并行做两件事：实现选择文件、填写点评与保存的共用流程，同时尽早在目标真机验证连续录音。这样即使采集交互需调整，其他来源和下游模块仍可按同一份数据交接继续开发。
