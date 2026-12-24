# OpenSpec 与 GitHub 协作写作手册

第一次加入这个项目，可以跟着本手册完成一轮协作。你会从一句产品想法开始，把它写到正确的 OpenSpec 文档里，检查草稿，开分支，把它推到 GitHub，请同伴审阅。中途发现写错了，也能按改动所处的阶段恢复。

贯穿手册的例子是**细化灵感库的「看展拍照说一句」**。项目的其他模块也可以照同样的流程协作。

本轮按 [Codex 与 Ardot 项目设计](../openspec/changes/add-cross-media-creation-prototype/design.md) 协作。文中的看展拍照继续作为导入示例。讨论作品侧需求时，请分别写清通感保留的来源、Codex 的判断与 Ardot 可核实的结果。新版本见[首版验证说明](inspiration-library-mvp.md)。

## 1 第一次打开项目

### 在 Agent 里开始

已经拿到项目文件夹时，在 Agent 里打开包含 `AGENTS.md`、`README.md` 和 `openspec/` 的那一层。需要从 GitHub 下载时，先按下节克隆。支持仓库 `AGENTS.md` 的工具会从中加载项目规则。使用其他工具时，可以直接让它读两个文件。 [Codex 的 AGENTS.md 指南](https://learn.chatgpt.com/docs/agent-configuration/agents-md)

下面这段可以作为发给 Agent 的第一句话。

> 我第一次在这个项目里协作。我想细化看展拍照和录音。请先读 `AGENTS.md` 和 `docs/writing-workflow.md`，检查我是否已经打开正确的文件夹。先告诉我当前适合做的一小步，用中文解释成功后会看到什么。

你也可以随时说「这步请你替我做，然后解释结果」或「先让我自己试一遍」。登录 GitHub 时，在自己的浏览器完成账号授权。

### 通感项目里的四个入口

请在 Codex 打开含 `AGENTS.md` 的项目根目录。已有副本拉取更新后，新开项目会话。下面四个 Skill 都在项目里，可以点链接看它们的工作方式。用自然语言描述目的也可以，Agent 会按启动说明找到对应文件。

| 你想做的事 | 可以直接发给 Agent 的话 | 这一步会改变什么 |
| --- | --- | --- |
| [写提案](../.agents/skills/tonggan-propose/SKILL.md) | `$tonggan-propose` 把我们确认的“找回上周拍的窗户”写成一份提案，先查有无同一变更 | 新建或修订本地规格材料，列出待决定的体验 |
| [审阅](../.agents/skills/tonggan-review/SKILL.md) | `$tonggan-review` 只读检查这份设计，尤其看权限取消后还能不能看到旧结果 | 返回依据和遗漏，审阅者不改文件 |
| [实施](../.agents/skills/tonggan-apply/SKILL.md) | `$tonggan-apply` 按指定变更实施第一组，验收后告诉我怎么复查 | 在委托范围内改代码、跑测试并更新任务 |
| [归档](../.agents/skills/tonggan-archive/SKILL.md) | `$tonggan-archive` 只归档我指定且已验收的变更 | 核实通过后合并有效规格，移动这份变更并更新引用 |

只想讨论时说“先帮我探索方案，暂时不写文件”。如果看不到 Skill 菜单，先确认打开了仓库根目录，再说“按 `.agents/skills/tonggan-propose/SKILL.md` 带我写提案”。无需复制全局 Skills、配置个人目录或执行 `openspec init`。这些工具也不会因为写完提案就自动推送 GitHub。

需要独立审阅时，让未参与该部分的同伴或获准的独立 Agent 阅读原始需求、变更路径、代码基线和未提交范围。主笔把真实意见登记在 `review.md`，写明待审、阻塞、通过或已失效。设计完成后审一次，涉及共享接口、权限、存储或恢复的重要组完成后审该组，交付前再查一次跨组结果。尚未安排独立审阅时可以先自己核对，记录为自查。

### 看懂五个词

| 词 | 在这次协作里是什么意思 |
|---|---|
| **仓库** | 项目文件和版本历史。本地有一份，GitHub 有一份。 |
| **分支** | 从某个版本开出来的独立工作线。本项目用 `main` 作共同基线。 |
| **提交（commit）** | 把选好的修改存成一次带说明的本地版本。 |
| **推送（push）** | 把本地已经提交的版本送到 GitHub 的某个分支。 |
| **拉取请求（PR）** | 请求把工作分支合到共同分支。双方可以在网页里查看逐行差异和留言。 |

### 检查工具和权限

Git 用来保存版本，Node.js 和 npm 用来安装这里演示的 OpenSpec CLI，`gh` 是可选的 GitHub 命令行工具。打开终端，按当前需要逐条运行下面的命令。Windows 可以使用 PowerShell 或 Git Bash。命令找不到时，把命令和报错交给 Agent，让它按你的操作系统指导安装。 [Git 下载](https://git-scm.com/downloads) · [Node.js 下载](https://nodejs.org/en/download) · [GitHub CLI 安装说明](https://github.com/cli/cli#installation)

```text
git --version
node --version
npm --version
openspec --version
gh --version
```

### 不想全局安装时

只看方案可以直接读 Markdown。需要运行 CLI 时，本手册使用 **OpenSpec 1.3.1**。已有 Node.js 和 npm 就可以在项目根目录让 Agent 运行以下命令，首次需要联网下载工具。推荐 Node.js 22.20 或更新版本。

```text
npx --yes @fission-ai/openspec@1.3.1 schema which tonggan --json
npx --yes @fission-ai/openspec@1.3.1 list --json
```

第一条应显示 `"source": "project"`，路径以 `openspec/schemas/tonggan` 结尾。第二条显示现有变更。后文的 `openspec` 都可以替换成 `npx --yes @fission-ai/openspec@1.3.1`。离线且未缓存 CLI 时先读[流程与七类模板](../openspec/schemas/tonggan)，将未执行的机器校验列为待办。

习惯全局命令的同伴也可以选择以下安装方式。 [OpenSpec 官方说明](https://github.com/Fission-AI/OpenSpec)

```text
npm install -g @fission-ai/openspec@1.3.1
openspec --version
```

本项目的 GitHub 仓库是公开的，任何人都可以看。要把分支推到项目仓库，先登录自己的 GitHub 账号并接受维护者的协作者邀请。维护者如果希望你通过 Fork 协作，可以按第 7 节操作。 [项目仓库](https://github.com/york-zhouuu/cross-media-creation-agent) · [GitHub 邀请协作者说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/inviting-collaborators-to-a-personal-repository)

### 从 GitHub 克隆项目

在准备放项目的目录运行下面两条命令。第一条下载带版本历史的项目，第二条进入它。已经有这个仓库的本地副本时，直接打开已有文件夹。 [GitHub 克隆指南](https://docs.github.com/en/repositories/creating-and-managing-repositories/cloning-a-repository)

```text
git clone https://github.com/york-zhouuu/cross-media-creation-agent.git
cd cross-media-creation-agent
```

打开项目后检查当前目录和远端。`git status --short --branch` 的第一行会告诉你所在分支，`git remote -v` 会列出 `origin` 指向的远端。`origin` 是本地为克隆来源起的名字。 [GitHub 克隆指南](https://docs.github.com/en/repositories/creating-and-managing-repositories/cloning-a-repository)

```text
git status --short --branch
git remote -v
```

使用 HTTPS 克隆时，可以通过 GitHub CLI 在浏览器登录，然后让 Git 使用已登录的凭据。先运行登录命令，按浏览器提示用自己的账号授权，再设置 Git 并查状态。仓库已有能用的 SSH 推送时，可以沿用它。 [GitHub CLI 登录](https://cli.github.com/manual/gh_auth_login) · [配置 Git 凭据](https://cli.github.com/manual/gh_auth_setup-git)

```text
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git --hostname github.com
gh auth status --hostname github.com
```

初次在本仓库提交时，Git 需要知道提交署名。把下面两项引号里的示例换成你的姓名和邮箱。公开仓库可以使用 GitHub **Settings → Emails** 提供的 `noreply` 地址，提交记录会使用你在这里配置的邮箱。 [GitHub 提交邮箱说明](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address)

```text
git config user.name "你的署名"
git config user.email "你的 GitHub 提交邮箱"
```

## 2 写之前先弄清要改哪一段

OpenSpec 把一次打算做的改动放进一个目录。项目的整体变更 `add-cross-media-creation-prototype` 管创作目标和阶段交接。具体的采集、写库、特征生产和召回另有负责文档，先查下表。每一轮可以集中写一个体验，例如「按快门后录音继续」。一个变更允许反复修订。

```text
openspec list --json
openspec status --change add-cross-media-creation-prototype
```

`openspec list` 帮你确认正在讨论哪项变更。`openspec status` 展示这项变更自己的流程。上面的整体变更和新建变更都用 [tonggan](../openspec/config.yaml)，有七类文档。另外五份保留 `spec-driven` 的变更仍有四类文档。`4/4` 或 `7/7` 只表示相应材料已存在。还要看任务、审阅结论和可复查的验收结果。

### 四个核心变更在哪里

| 你想核对什么 | 负责的变更和用途 | 设计与验收 |
| --- | --- | --- |
| 找回后怎样用到作品，哪些环节能演示 | [整体创作 A1–A4](../openspec/changes/add-cross-media-creation-prototype/impact.md) | [详细设计](../openspec/changes/add-cross-media-creation-prototype/detailed-design.md) · [任务](../openspec/changes/add-cross-media-creation-prototype/tasks.md) · [审阅](../openspec/changes/add-cross-media-creation-prototype/review.md) |
| 原件、选段和每句话怎样保存、回听 | [记录与声音 R1–R4](../openspec/changes/add-inspiration-records-and-sound-capture/impact.md) | [详细设计](../openspec/changes/add-inspiration-records-and-sound-capture/detailed-design.md) · [任务](../openspec/changes/add-inspiration-records-and-sound-capture/tasks.md) · [审阅](../openspec/changes/add-inspiration-records-and-sound-capture/review.md) |
| 断网后怎样补传，何时能说电脑已收 | [手机交接 M1–M4](../openspec/changes/pair-mobile-capture-relay/impact.md) | [详细设计](../openspec/changes/pair-mobile-capture-relay/detailed-design.md) · [任务](../openspec/changes/pair-mobile-capture-relay/tasks.md) · [审阅](../openspec/changes/pair-mobile-capture-relay/review.md) |
| 孩子说的话怎样变成可纠正的检索线索 | [特征与标签 T1–T5](../openspec/changes/produce-inspiration-traits/impact.md) | [详细设计](../openspec/changes/produce-inspiration-traits/detailed-design.md) · [任务](../openspec/changes/produce-inspiration-traits/tasks.md) · [审阅](../openspec/changes/produce-inspiration-traits/review.md) |

例如“拍照说一句”从 M2 的取景和录音开始，M3 将一次提交交给 R1。电脑核实原件和定位后就能确认收下。T1–T3 解释何时有转写、如何查到那扇窗、听错了怎么改。想把结果用到作品，再看 A2–A4。编号是这些文档里的用途标记，CLI 使用目录名。

[图片圈选](../openspec/changes/capture-image-regions/proposal.md)、[QQ 音乐](../openspec/changes/capture-qq-music-links/proposal.md)、[文字摘录](../openspec/changes/capture-text-excerpts/proposal.md)、[声音选段页](../openspec/changes/connect-codex-sound-picker/proposal.md)、[Ardot 星形实验](../openspec/changes/verify-ardot-star-rhythm/proposal.md)保留原流程。续写时先读对应目录的 `.openspec.yaml`。一个主题跨两份变更，就在双方注明交接位置。

### 拿看展拍照练习读文档

| 文件 | 回答的问题 | 看展拍照的例子 |
|---|---|---|
| [impact.md](../openspec/changes/pair-mobile-capture-relay/impact.md) | 影响哪条体验 | 收下时保留语音和授权，回家还能找到原图。 |
| [proposal.md](../openspec/changes/add-cross-media-creation-prototype/proposal.md) | 为什么做，这一轮涉及哪些能力 | 给孩子一个在取景时留住当下感想的入口。 |
| [design.md](../openspec/changes/add-cross-media-creation-prototype/design.md) | 用户怎么走，系统怎么交接，遇到中断怎么继续 | 进入取景、授权、看到录音计时、按快门、说完、回听、收下。接着描述麦克风未授权或录音中断时可走的路径。 |
| [detailed-design.md](../openspec/changes/produce-inspiration-traits/detailed-design.md) | 系统怎样把数据交给下一步 | 转写产生有证据的线索，点开时能回到原位置。 |
| [灵感库规格](../openspec/changes/add-cross-media-creation-prototype/specs/inspiration-library/spec.md) | 什么输入会产生什么可观察的行为 | 说到一半按快门，确认页可以回听快门前后，最后在同一条灵感里看到图和声音。 |
| [tasks.md](../openspec/changes/add-cross-media-creation-prototype/tasks.md) | 开发按什么顺序做，怎样认定某项完成 | 先定图和音的交接，再做取景与回放，最后让录音和照片一起入库。 |
| [review.md](../openspec/changes/produce-inspiration-traits/review.md) | 哪些结论可以复查 | 分辨真实中文样本、固定句子和还未完成的儿童试玩。 |

想法还在讨论时，可以先说「请探索看展拍照，查移动端录音依据，给我两种可操作的流程，写成一段供我们对齐」。方向明确后再说「请把选定的流程写进现有变更的设计、规格和任务」。正式写入可用仓库自带的 `$tonggan-propose`。已有变更保留自己的 `.openspec.yaml`，不用为换流程重建目录。

确实有一个独立主题需要单独评审时，可以创建一个独立的变更。先请 Agent 用 `openspec list --json` 检查现有条目，然后将下面的示例名换成这次主题的英文短名，用小写字母和连字符组成。命令会创建目录和变更元数据，接着按 CLI 给出的文件顺序写。 [OpenSpec 官方说明](https://github.com/Fission-AI/OpenSpec)

```text
openspec new change refine-inspiration-import --schema tonggan
openspec status --change refine-inspiration-import --json
openspec instructions impact --change refine-inspiration-import --json
openspec status --change refine-inspiration-import
```

## 3 建一个自己的写作分支

开始改文档前先运行 `git status --short --branch`。如果结果列出了 `M` 或 `??`，请先让 Agent 看看这些改动属于谁、这一轮要带走哪些。` M` 常表示尚未暂存的修改，`M ` 表示已暂存的修改，`??` 是 Git 尚未追踪的文件。你也可以用常规的 `git status` 查看解释更完整的版本。

如果这轮是在重新克隆或已确认没有待处理改动的工作区开始，依次运行下面三条。`git pull --ff-only origin main` 只在本地 `main` 能直接快进时更新它。遇到分叉提示时，让 Agent 根据本地和远端的历史解释原因。 [Git pull 说明](https://git-scm.com/docs/git-pull) · [Git switch 说明](https://git-scm.com/docs/git-switch)

```text
git switch main
git pull --ff-only origin main
git switch -c docs/inspiration-import
```

确认方式是再运行 `git status --short --branch`，看第一行是否显示 `docs/inspiration-import`。已经建过这个分支时，用 `git switch docs/inspiration-import` 继续。多人各写一块时，分支名可以分别用 `docs/inspiration-storage`、`docs/inspiration-tags`、`docs/inspiration-recall`。同一份文件也能分工，双方提前说清各自要动哪一节，共用的字段和交接由相关作者一起看过再合并。

## 4 把一个想法写成可审阅的 OpenSpec

### 从实际操作开始

把需求写成一次看得见的体验。下面是一段可以直接发给 Agent 的请求，主题是「看展拍照说一句」。

> 孩子在展厅点「拍照说一句」，取景时显示正在录音。按快门后他还能把剩下的话说完。点「完成」后先确认照片和录音，再点「收下」。如果麦克风中断，已经拍的照片要能保留，他也能再补一句。请对照当前规格，查清技术依据，把这段体验写到合适的文件里，并标出还需在手机上确认的地方。

先把孩子看到的界面、操作、反馈和恢复动作写清，再写模块之间交付的数据。这个项目的目标是一场能完整操作、能讲清价值的 Demo，可以按模块逐段打磨。现有的导入、存储、特征与标签生产、召回设计都从同一份真实素材和同一个使用故事出发。改动涉及下一个模块时，请在该处写清交付的数据和它怎样被使用。

### 看 CLI 给的写作模板

新变更在[项目配置](../openspec/config.yaml)中选择 [tonggan 工作流](../openspec/schemas/tonggan/schema.yaml)。先看 `status`，再按可写的产物编号读 `instructions`。第 2 节示例从 `impact` 开始。模板里有写作提示，复制时删掉提示和无关小节。

| 产物编号 | 写完应能回答的问题 |
| --- | --- |
| [impact](../openspec/schemas/tonggan/templates/impact.md) | 原来谁用这份数据，改了会影响哪些入口，哪些工作可并行？ |
| [proposal](../openspec/schemas/tonggan/templates/proposal.md) | 孩子最终能做什么，保留哪些体验，本轮交付到哪里？ |
| [design](../openspec/schemas/tonggan/templates/design.md) | 谁负责确认事实，方案有何取舍，哪些方向已经决定？ |
| [detailed-design](../openspec/schemas/tonggan/templates/detailed-design.md) | 入口和状态如何衔接，掉线、重试、纠正、撤权后谁继续处理？ |
| [specs](../openspec/schemas/tonggan/templates/spec.md) | 每个能力有哪些可验证行为和具体场景？ |
| [tasks](../openspec/schemas/tonggan/templates/tasks.md) | 哪组先交付，谁负责接入，哪些证据表示完成，如何回退？ |
| [review](../openspec/schemas/tonggan/templates/review.md) | 谁独立审过哪个版本，发现了什么，哪里仍缺依据？ |

详细设计和分能力规格都依赖概要设计，两者对齐后再拆任务。若 CLI 显示 `blocked` 并建议使用其他 Skill，先让 `$tonggan-propose` 根据缺件清单接着写，不用另装全局 Skill。普通变更集中说明方案和待定项。跨模块公共方向尚未确定时，先用概要设计和用户对齐，再展开细节。已经确认的决定直接引用。

下面是旧变更的四类材料示例，续写时仍按原流程操作。 [OpenSpec 官方说明](https://github.com/Fission-AI/OpenSpec)

```text
openspec instructions proposal --change capture-image-regions --json
openspec instructions design --change capture-image-regions --json
openspec instructions specs --change capture-image-regions --json
openspec instructions tasks --change capture-image-regions --json
```

### 按一个行为写一条需求

下面是一段写法示例。`SHALL` 表示系统必须具备的行为。每条需求至少配一个可观察的场景，让别人知道在什么条件下应看到什么。`Requirement` 是三级标题，`Scenario` 是四级标题。

```markdown
## ADDED Requirements

### Requirement: 拍照和口述作为同一条灵感保存

系统 SHALL 在获准录音后支持边取景边录音。孩子确认保存时，照片和录音 SHALL 关联到同一条灵感。

#### Scenario: 说到一半按快门

- **WHEN** 孩子在录音期间按快门，接着说完并确认保存
- **THEN** 打开保存的灵感可以看见照片，也可以回听快门前后的录音
```

这个项目的灵感库已经有相关需求。修改时先找到原来的那条，保留还有效的情境，再补本轮变化。`ADDED` 用于相对已归档规格新增的行为。如果另一个新变更要改已经归档到 `openspec/specs/` 的需求，用 `MODIFIED` 并带上完整的修订后需求和相关场景。让 Agent 根据 CLI 当前模板检查应选哪种操作。

## 5 检查草稿并做一次本地提交

### 检查 OpenSpec 和文件差异

先运行严格校验。使用本项目现有变更时可原样运行下面的命令。使用其他变更时把命令中的名称换成实际名称。期望看到 `is valid`。还要读一遍实际内容，确认产品范围、体验细节、规格场景和任务能对应起来。

```text
openspec schema validate tonggan
openspec validate add-cross-media-creation-prototype --type change --strict --no-interactive
openspec validate --all --strict --no-interactive
git diff --check
git status --short
```

看一份文件具体改了什么，可以用下面的命令。`-` 开头的行是旧稿中被移除的内容，`+` 开头的行是这次增加的内容。新文件可以从编辑器打开阅读全文。

```text
git diff -- openspec/changes/add-cross-media-creation-prototype/design.md
```

### 选要分享的文件

`git add` 选定本次提交包含的文件。下面演示只提交设计和灵感库规格。若本轮还有需要分享的提案或任务，分别按实际文件路径添加。公共仓库的提交应当只包含适合公开的项目资料。提交前尤需查看文件清单以及内容，原始会议材料和个人信息放在本地工作资料里。

```text
git add -- openspec/changes/add-cross-media-creation-prototype/design.md
git add -- openspec/changes/add-cross-media-creation-prototype/specs/inspiration-library/spec.md
git diff --cached --name-only
git diff --cached --check
git diff --cached
```

`--cached` 看的就是下一次提交准备带走的版本。已经暂存又继续修改同一文件时，需再 `git add` 一次才会带上最新内容。确认这份清单和差异后做一次提交，最后一行用来确认提交号和说明。

```text
git commit -m "细化看展拍照和录音的规格"
git log -1 --oneline
```

## 6 推送到 GitHub 并请同伴审阅

### 第一次推送分支

先用 `git branch --show-current` 确认分支名，用 `git remote -v` 确认远端归属。跟着示例时，第一次把这个分支推上去用下面的命令。`-u` 会记下本地分支和远端分支的对应关系。成功后会看到 `[new branch]` 或已推送的提交范围。刷新 GitHub 的分支列表，也能看到自己的分支。 [Git push 说明](https://git-scm.com/docs/git-push)

```text
git branch --show-current
git push -u origin docs/inspiration-import
```

以后同一个已设置跟踪关系的分支，先修改、暂存、提交，再运行 `git push`。可以用 `git status --short --branch` 看它是否还比远端多几个提交。

### 在网页开 PR

1. 打开项目的 [Pull requests 页面](https://github.com/york-zhouuu/cross-media-creation-agent/pulls)，点 **New pull request**。刚推送后也可能出现 **Compare & pull request**。
2. 检查 **base** 是 `main`，**compare** 是你的 `docs/inspiration-import`。确认网页显示的是你想交给同伴看的文件。
3. 标题写清改动，例如「细化看展拍照和录音」。正文可以写成三小段，分别说明做了什么、运行过哪些检查、希望对方重点看哪个产品问题。
4. 讨论中的文档可以开 **Draft pull request**。准备好审阅后转为正式 PR，把链接发给一起协作的人。 [GitHub 创建 PR 指南](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request)

下面是 PR 正文的写法。

> 这次把边拍边说细化到取景、录音状态、确认和中断恢复，并和灵感库任务对齐。OpenSpec 严格校验已通过。请重点看录音中断时先保留照片，再补录一句的流程是否顺手。

### 收到意见以后

在原来这个分支继续改、暂存、提交并推送，已有 PR 会更新。改完在 **Files changed** 栏读一遍差异，回复你怎么处理了意见。审阅完成后，由负责合并的协作者在 PR 页面使用合并按钮，页面会显示 **Merged**。想写下一个主题时，先让工作区处于可切换状态，再切回 `main` 用 `git pull --ff-only origin main` 同步。 [GitHub 创建及更新 PR 指南](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request)

## 7 使用 Fork 协作

没有项目仓库的推送权限时，也可以在 GitHub 页面点 **Fork**，得到你自己账号下的副本。克隆自己副本的 HTTPS 地址。此时 `origin` 指向你的副本，另用下面的命令把原仓库登记为 `upstream`。 [GitHub Fork 指南](https://docs.github.com/en/pull-requests/how-tos/work-with-forks/fork-a-repo)

```text
git remote add upstream https://github.com/york-zhouuu/cross-media-creation-agent.git
git remote -v
```

在新一轮协作前，可在清理好当前工作区后，从原项目的新版本开分支。下面的命令将原项目的引用取到本地，再从它的 `main` 开出自己的写作分支。完成提交后，仍然推送到自己的 `origin`。

```text
git fetch upstream
git switch -c docs/inspiration-import upstream/main
git push -u origin docs/inspiration-import
```

创建 PR 时点 **compare across forks**。**base repository** 选 `york-zhouuu/cross-media-creation-agent`，**base** 选 `main`。**head repository** 选你的副本，**compare** 选你的写作分支。先看差异再创建 PR。 [GitHub 从 Fork 创建 PR 指南](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request-from-a-fork)

## 8 写错了怎么恢复

先看改动进行到哪一步，再选恢复动作。排查时可以先用前三条命令，分别看当前分支、待提交的内容和最近的提交。需要看编辑器改了什么时，加跑 `git diff`。

```text
git status --short --branch
git diff --cached
git log -5 --oneline
```

| 当前状态 | 适合的恢复方式 |
|---|---|
| **改了文件，还没提交** | 修正那几段，可先复制保留的文字。确认要回到已提交版本时，可以针对一个已跟踪的文件恢复。 |
| **把文件误加到了暂存区** | 从暂存区移出去，保留编辑器里的工作。 |
| **已经提交，尚未推送** | 改好后再提交一次，或者创建一条反向提交。 |
| **已推送，PR 还没合并** | 在同一分支修正或 revert，再推送，PR 会更新。 |
| **已合并进 `main`** | 从合并后的 PR 发起 Revert，或从最新 `main` 开一个恢复分支，提交反向改动并走 PR。 |

### 取消暂存或恢复一个文件

误把 `design.md` 放进下一次提交时，运行这一条。它把这份文件移出暂存区，工作区里的文字仍在。用 `git status --short` 或 `git diff` 可以随后确认。 [Git restore 说明](https://git-scm.com/docs/git-restore)

```text
git restore --staged -- openspec/changes/add-cross-media-creation-prototype/design.md
```

如果想把**该文件在工作区里的改动全部舍弃**，先查看 `git diff`，保存你想保留的段落，再对已经取消暂存的文件运行下条命令。它用最近一次提交里的该文件覆盖当前编辑内容。对 `??` 的新文件，可以在编辑器里自行挪到备份位置。 [Git restore 说明](https://git-scm.com/docs/git-restore)

```text
git restore --source=HEAD --worktree -- openspec/changes/add-cross-media-creation-prototype/design.md
```

### 撤销一个已经完成的提交

`git revert` 新建一个提交，把指定提交引入的改动反向应用。原提交和恢复记录都在历史里。先保存手头工作，确认工作区干净，再用 `git log` 和 `git show` 核对你要撤销的提交。把下方示例 `abc1234` 换成实际查到的**普通提交**的编号。只想修正提交中的一小处时，直接编辑并做一条修正提交即可。 [Git revert 说明](https://git-scm.com/docs/git-revert)

```text
git log -5 --oneline
git show abc1234
git revert --no-edit abc1234
git log -2 --oneline
```

如果碰到冲突，`git status` 会列出具体文件。想继续时，请 Agent 先展示两边的内容，保留仍然有效的文字，解决后 `git add` 对应文件，再 `git revert --continue`。决定退出这次恢复时，使用 `git revert --abort`。分支已经在 GitHub 时，恢复提交也要 `git push` 才会同步。 [Git revert 冲突处理](https://git-scm.com/docs/git-revert)

### 恢复已经合并到主分支的改动

到 GitHub 打开已合并的原 PR。若页面提供 **Revert** 且你有仓库写权限，点它创建一条新的恢复 PR，先看差异再合并。若按钮不可用、发生冲突，或历史里有合并提交，请 Agent 从最新 `main` 开恢复分支，先定位 PR、目标提交和后来重叠的文字，再按实际情况做反向提交。这样其他协作者也能审阅这次恢复。 [GitHub 回滚 PR 指南](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/reverting-a-pull-request)

## 9 常见卡点

| 遇到的情况 | 先做什么 |
|---|---|
| `openspec` 找不到 | 运行 `node --version` 和 `npm --version`，按第 1 节安装对应 CLI，重开终端。 |
| `not a git repository` | 在 Agent 里重新打开包含 `AGENTS.md` 和 `openspec/` 的那个克隆目录，再跑 `git status`。 |
| `Permission denied` 或推送返回 `403` | 查看 `git remote -v` 和 `gh auth status --hostname github.com`，对照登录账号、远端和协作者邀请。通过 Fork 协作时，推送目标是你自己的副本。 |
| `non-fast-forward` | 用 `git fetch origin` 更新远端信息，再让 Agent 检查本地和远端各有哪些提交。和同伴共用分支时，先把对方的改动一起纳入处理。 |
| OpenSpec 报规格错误 | 先看报告指到哪个文件，检查 `Requirement`、`Scenario` 标题级别和每条需求的场景。修好后重跑严格校验。 |
| 分支切换被本地改动挡住 | 先保留编辑中的工作，用 `git status` 和 `git diff` 看是哪些文件，再决定将它们提交到合适的工作分支或继续编辑。 |
| 解决冲突时不知道哪些话应该保留 | 让 Agent 展示本地和对方两版、各自想表达的规则，以及建议合成的文字。核对后再继续提交。 |

## 10 把这次协作交给下一位

每一轮可以用下面的简短消息结束。它让同伴能马上找到你写的内容和需要决定的地方。

> 我在 `docs/inspiration-import` 细化了拍照说一句，更新了设计和灵感库规格。OpenSpec 严格校验通过。PR 链接在这里。请重点看录音中断后保留照片、补录一句的交互。下一轮可以继续写相册截图怎么保留出处。
