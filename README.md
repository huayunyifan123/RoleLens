# RoleLens · 求职练习工作台

[English](README.en.md) · [演示视频 MP4](demo.mp4) · [部署指南](TEAM.md) · [自动评测](https://github.com/huayunyifan123/RoleLens/actions/workflows/semantic.yml)

把岗位要求对应到简历原句，再用项目资料练习面试。试问「项目如何处理重复订单？」核对回答是否有实现依据。

## 先试哪种模式

- **只想体验**　下载仓库并打开 `index.html`，使用内置示例，无需模型。
- **想看检索、生成和复核**　在仓库目录运行以下 PowerShell 命令。需要 Docker Compose v2 和可用的模型下载网络。

```powershell
$env:USE_OLLAMA="1"
docker compose --profile ai up -d --build --wait
docker compose --profile ai exec ollama ollama pull qwen2.5:1.5b
docker compose exec app cat /data/accounts.json
```

仅由本机管理员查看最后一条命令输出，勿粘贴到公开日志。打开 http://127.0.0.1:8787 ，用对应账号登录。点「模拟面试」，展开「项目知识库」，上传项目文件并保存到账号，再点「智能工作流」。关闭服务用 `docker compose --profile ai down`，数据卷会保留。

## 工作流架构

![RoleLens 从账号隔离、检索到草稿审校的架构](architecture.svg)

工作流对账号中保存的项目使用 BM25，模拟面试页另有可选的 BGE 语义重排入口。 页面先显示流式草稿。模型复核与 MCP 依据检查都通过后，正文和引用分开展示。发现问题时先从首条证据中选取与问题匹配的句子，再做一次规则检查。无法找到合适原句或再次触发规则时拒答。模型请求遇到可恢复的超时、限流或部分服务故障，最多重试两次。取消请求或权限错误不会重试。

## 如何看评测

| 评测 | 规模 | 检查内容 |
| --- | --- | --- |
| [中文检索](zh108.json) | 24 段，96 个有答案问题，12 个无答案问题 | Hit@1、Hit@3、MRR@3、无答案返回空的数量 |
| 旧版检索 | 36 题 | 作为独立对照，保留历史题目与计分方式 |
| RAGAS 忠实度 | 3 道英文合成题 | 同轮分别评估草稿和最终正文，标明模型或摘录模式 |

按 [语义检索指南](SEMANTIC.md) 准备权重，运行 `python semantic_zh.py`。按 [自动测试配置](.github/workflows/semantic.yml) 复现双账号、重试、生成和浏览器验证。中文题评测检索，不能用来推算生成忠实度。抽取原句仍可能答非所问，请核对来源。仅在可信本机使用，离线网页和 Docker 版的存储方式不同。

## 单机版与开发说明

[![RoleLens verification](https://github.com/huayunyifan123/RoleLens/actions/workflows/check.yml/badge.svg)](https://github.com/huayunyifan123/RoleLens/actions/workflows/check.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-176257)](LICENSE)

粘贴一份岗位描述和一份简历，找出哪些要求有项目经历支撑，再针对薄弱项练习面试。界面为中文，示例材料为虚构内容。

Local-first résumé review and interview practice. Trace each skill to source lines, check edits for unsupported claims and optionally use a local Ollama model for interview questions, follow-ups and rewriting.

## 用 NoteTrace 练项目面试

[安装可选的 BGE 中文语义检索与 Reranker](SEMANTIC.md)。

进入「模拟面试」，展开「项目知识库 · NoteTrace」，点「试用 BM25 源码」查看真实检索实现。也可以导入单个 UTF-8 项目文件（MD、TXT、PY、JS、TS，最大 256 KB）。本机服务还支持不超过 5 MB 的文本 PDF 与 DOCX，输入技能或技术词，再点「检索原文」。本题默认使用当前岗位技能作为检索词。

默认使用 [BM25 与向量混合检索](RETRIEVAL.md)，可切换单路查看结果。运行 `node evaluate.js --details` 对照三种排序方式。

浏览器复用 [NoteTrace](https://github.com/huayunyifan123/NoteTrace) 的分段、中文双字词与 BM25 排序代码，保留最多三条命中及其行号。离线点「用首段练习」可看原文并回答固定问题。本机 Ollama 在线时可点「模型依据原文出题」。模型接收岗位、技能和命中正文，返回问题和段落编号。程序核对编号和词语重合，再展示对应原文。词语重合无法证明问题中的推断正确，请人工核对。无命中时保留原题。

离线模式的资料留在本页，重新加载后丢失。出题会替换当前题，后续追问沿用原有回答流程。导出的复盘含所选原文和文件名，请避免导入或分享敏感资料。内置源码为 NoteTrace 的本地快照，许可见 notetrace.js。

## 30 秒体验

[下载源码](https://github.com/huayunyifan123/RoleLens/archive/refs/heads/main.zip)，解压后用现代浏览器打开 **index.html**。离线功能无需安装依赖或申请 API Key。

1. 先点「仅提及」，选择 Docker。右边会同时显示岗位原句和简历第 9 行，解释为什么“了解 Docker”只算提及。
2. 点「练习这一项」，输入你会如何排查同事电脑上的启动失败，再点「检查回答」。页面会提示场景、行动、验证、边界哪些还值得补充。可以继续作答，每题最多保存五条补充回答，随报告一起导出。
3. 进入「简历打磨」，在草稿里加入一项原文没有的数字，观察核对提醒。只采纳真实的修改。
4. 点「导出报告」下载复盘 Markdown、采纳后的纯文本简历，或通过浏览器打印为 PDF。**刷新或重新分析会清空本轮练习。**

演示里的 64% 来自 7 ÷ 11，分母包含加分项。它仅描述规则识别的实践描述覆盖率，无法推断个人能力、简历通过率或录用概率。

## 三种运行方式

| 功能 | 直接打开网页 | Python 本机服务 | 本机服务 + 本地模型 |
| --- | :---: | :---: | :---: |
| 粘贴、TXT / MD 导入、逐行对照 | ✓ | ✓ | ✓ |
| 手动改写、核查、题库、结构提示、导出 | ✓ | ✓ | ✓ |
| PDF / DOCX 正文提取 | — | 安装解析依赖后 | 安装解析依赖后 |
| 模型出题、追问、改写、查看调用步骤 | — | — | ✓ |

### Windows 一键运行 AI

Windows x64 电脑装有 Python 3.10+，并有 9 GB 剩余空间时，解压项目并双击 **RoleLens-AI.cmd**。首次运行需要联网。它会检查本机 Ollama，按需下载并校验官方便携版，拉取 Qwen2.5 1.5B，再用虚构材料测试三个功能。验证通过后会打开练习页面。详见[本机运行说明](本机运行说明.md)。

### 本机服务

建议使用 Python 3.11 或 3.12。在解压目录运行下列命令，Windows 也可在创建环境后双击 `start.cmd`。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py --open
```

macOS / Linux 使用 `.venv/bin/python` 替代上面的虚拟环境解释器路径。服务仅监听 [127.0.0.1:8787](http://127.0.0.1:8787)，用 Ctrl+C 停止。没有文档解析依赖也能启动并粘贴文本。

### 可选模型

1. 安装并启动 [Ollama](https://ollama.com/)，运行 `ollama pull qwen2.5:1.5b`。首次下载需要网络和磁盘空间。
2. 启动 Python 服务，刷新页面，查看右上角的「本机模型在线」。换用其他本地模型时，在启动服务前设置环境变量 `ROLELENS_MODEL` 为 `ollama list` 中的完整名称。选择支持结构化输出的本地模型。
3. 在「模拟面试」中点「本机模型定制题目」或「模型追问」。在「简历打磨」中点「模型改写建议」，核实后再采纳。模型不可用时仍能用规则练习。

## 源码导航

| 文件 | 做了什么 |
| --- | --- |
| [engine.js](engine.js) | 技术别名、英文词边界、加分项、分句、肯定与否定描述、原文行号、出题顺序和草稿核查 |
| [app.js](app.js) | 组织页面状态，区分简历原文、草稿与已采纳行，处理文件和复盘导出 |
| [server.py](server.py) | 回环地址 HTTP 服务、请求来源与大小检查、内存解析 PDF 和 DOCX |
| [agents.py](agents.py) | 工具规划与校验、角色提示、模型适配、输出检查与调用记录 |
| [WALKTHROUGH.md](WALKTHROUGH.md) | 用一个例子跟读代码，练习回答面试追问 |

出题和追问时，规划器在给定的只读工具中选择一项。程序验证选择后取出对应信息，再调用同一模型出题或选择追问。工具选择格式错误时回退到默认工具。改写固定只读取所选原句，检查数字增删与部分夸大职责的措辞。常见动作词短距离重复时，重新基于原句生成一次，仍重复就保留原文。每个任务最多两次模型调用，禁止模型指定文件、执行命令或任意访问网站。

### 为什么面试题会标记“规则出题”？

一次真实验证中，模型要求候选人提交文件上传接口的单元测试代码。面试练习只需口头回答。现在程序检查题目格式、常见的索取代码或资料的说法，以及缺少经历时是否使用了假设语气。未通过时会改用程序生成的练习题，并在调用记录中标记“规则出题”。关键词检查可能误判，请勿粘贴公司源码、内部日志或访问凭证。

### 怎样练习第二轮追问？

以文件上传接口为例，初答可以写“我编写了上传接口”。点「检查回答」后，用实际做过的步骤补充答案并保存。页面自动更新结构反馈，列出比初答多提到的要点。删除补充后，进度和导出内容会一起更新。离线版也支持这套练习。

本机模型在线时，点「追问最新补充」。浏览器发送的作答内容限于最近一次回答及其对应的问题，另附本题技能、岗位和经历片段、答题提示、已练过的方向。完整历史保留在当前页面。后端在生成前从 JSON Schema 中删去已练过的方向，生成后再次校验。每题最多保存五次补充，按场景、操作、验证、局限、取舍去重。保存前可以重新生成，已保存的方向不会再出现。结构反馈只检查表达线索，不能判定回答是否正确。

### 为什么追问要引用原话？

一次模型联调中，回答只提到了上传空文件，模型却建议改测文件夹。为避免类似的无依据推断，程序会从已遮盖部分联系方式的本次回答中选取最多 12 个候选片段，每段最多 96 个字符。模型只能选择原句编号和追问方向。程序重新取出对应原句，并从场景、操作、验证、局限、取舍五类预设追问中选择一条。返回的编号或方向不合法时，改用尚未练过的预设问题并记录“规则追问”。这种设计限制了追问的自由度，也可能遗漏长回答靠后的细节。

## 限制与隐私

- 页面不主动保存历史，也不会代投简历。服务不将文档写入数据库。请先移除联系方式、证件号和公司内部信息，只导入可信文档。自行管理导出文件与浏览器、模型日志。
- 本机解析接口会收到所选文件全文。模型功能按需使用相关片段，Python 只请求本机的 Ollama 地址。使用前确认本机推理服务没有转发到云端。常见联系方式会被部分遮盖，无法保证全面匿名化。
- 文件最大 5 MB，简历最多 4 万字符，岗位描述最多 1.2 万字符。PDF 限 20 页以内、未加密且有文本层。扫描件需要另行 OCR。DOCX 提取普通段落与表格，复杂排版可能错序。
- 页面的分句和关键词规则可能误读复杂长句。按行整理经历，可补充最多 15 个自定义要求。结构检查无法验证技术正确性。模型可能编造内容，请逐条核实。
- 这是个人本机练习工具。请勿将自带的 Python 服务暴露到公网。

## 复现测试

在装有解析依赖的 Python 环境中，配合 Node.js 20+ 运行以下命令。

```sh
node test_engine.js
python -m unittest -v test_agents test_local_ai
python build.py
```

`python build.py` 生成独立的 `RoleLens.html`。保持本机服务运行，在另一个终端执行以下命令。

```sh
python -m pip install playwright
python -m playwright install chromium
python test_browser.py
# 需要已经启动 Ollama 并下载本地模型
python test_live.py
```

[GitHub Actions](https://github.com/huayunyifan123/RoleLens/actions) 在独立的 Ubuntu 环境分别检查浏览器流程和真实模型。浏览器任务生成桌面与手机预览及单文件网页。模型任务用虚构数据验证出题、两轮追问和简历改写。运行摘要中，第一轮追问下的 `next_turn` 记录第二轮的原句和方向。连通性测试不能证明模型的每条建议都正确。

[Windows 验证](https://github.com/huayunyifan123/RoleLens/actions/workflows/windows.yml) 在独立的 Windows 机器上从 ZIP 解压并执行启动器。可在源码目录用 `python package_windows.py` 重新打包。只有指定文件会进入压缩包，模型、日志和本机测试记录均不打包。

## License

[MIT](LICENSE) · 模型权重、第三方依赖分别适用其自身许可。
