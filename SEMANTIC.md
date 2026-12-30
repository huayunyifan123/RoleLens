# 本机语义检索

使用 Python 3.12 独立环境，在原项目依赖外安装 CPU 推理依赖。首次准备从 Hugging Face 下载两个模型，需联网并预留数 GB 空间。准备成功后在同一环境启动应用。

```sh
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r semantic-requirements.txt
python semantic.py --prepare
```

- NoteTrace 的 Python 知识库在启动前设置环境变量 NT_NEURAL=1（PowerShell 用 `$env:NT_NEURAL='1'`），再运行 `python knowledge.py`。请勿同时配置 NT_EMBED。原数据库的本地稀疏向量可保留。关闭变量可恢复旧版检索。
- RoleLens 运行 `python server.py --open`。在模拟面试的项目知识库中导入资料，再点“语义检索与重排”。原排序选择器用于离线三种模式。生成题目另需 Ollama。语义检索把当前文件的分段交给本机 Python，不会发送给模型托管网站。独立 HTML 不加载神经模型。
- 两个入口均使用 FAISS 增量索引，限 256 段，每段最多 1000 字，较长材料请拆分。输入截断至 512 tokens。只支持本地已缓存权重，缺失时报告错误。配置了外部生成服务时，NoteTrace 仍按原设置发送最终命中的片段等内容。

## 本机索引与风险检查

启用语义模式后首次查询会保存 FAISS IndexFlatIP 索引。NoteTrace 默认放在 NOTETRACE_HOME（默认 ~/.notetrace），RoleLens 放在 ~/.rolelens。设置 RAG_CACHE_DIR 可指定私有目录。索引含向量和内容摘要，不保存原文。只使用自己创建的可信缓存，勿导入他人索引。停止服务后删除 vectors.sqlite 即可清理。清空页面不会擦除磁盘缓存。

每次搜索按当前快照核对内容，删除过期向量，仅编码新增或修改的唯一片段，模型版本变化重建。SQLite 事务整体写入序列化索引。仅缓存最近一次语义查询的资料集，删除文档后旧向量可能留到下次非空检索，但不会用于其他内容。RoleLens 刷新后需重新导入项目。适合小型单用户知识库。

本地服务支持文本 PDF 和 Word DOCX（含表格），扫描件先 OCR。NoteTrace 对模型答案按句提示缺失或越界的引用、无依据数字和低词汇重叠。RoleLens 对项目题按选定引文检查，风险题退回重试。规则可能误报改写，无法识别所有语义矛盾或证实事实。

semantic_eval.py 使用临时目录，核对 FAISS 与直接点积、去重、顺序变化、替换、删除、模型更新，测试 PDF/DOCX 和六条风险样例。模型预热后测量含磁盘读写的索引阶段（不含问题编码和重排），另测 36 次完整检索含重排的 p50/p95，不含生成。

## 排序与复现

BAAI/bge-small-zh-v1.5 以归一化 CLS 向量计算余弦相似度。中文查询加入检索前缀。余弦高于 0.35 的候选与 BM25 正分候选各取前 20 名，按 RRF（常数 60）合并。BAAI/bge-reranker-base 对前 8 对问题和段落联合打分，剔除 logit 低于 -4 的候选。分数不是概率，阈值不保证杜绝误召回。资料索引以原分段序号回查，重排不改动原文。

运行 `python -m unittest test_semantic` 检查排序逻辑。另装 Node.js 20+，运行 `python semantic_eval.py` 比较网页原有稀疏混合、Python BM25、语义单路、融合、重排。测试含 15 段新材料、30 个有答案的改写问题和 6 个无答案问题，未沿用旧题。每题一个目标，MRR@3 未进前三计零，Empty 为无答案题中返回空的数量。该集合为人工构造的开发留出集，报告首轮结果，不代表生产表现。查看 GitHub Actions 的 Neural retrieval 任务日志核对模型提交版本和逐题结果。
