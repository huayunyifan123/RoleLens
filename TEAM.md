# 本机多用户版

从仓库根目录执行以下命令。需要 Docker Compose v2，先停止占用同端口的单机版。

~~~sh
docker compose up -d --build --wait
docker compose exec app cat /data/accounts.json
~~~

打开 http://127.0.0.1:8787 ，用第二条命令显示的 alice 或 bob 及对应随机口令登录。只有管理员应查看全部口令。不同账号请使用不同浏览器配置文件，HTTP Basic 凭据会留在浏览器会话中。仅在可信本机使用，不要对公网开放。管理员可在数据卷中替换 accounts.json（用户名用 ASCII，口令用独立随机长串），重启 app 生效。不要共享数据卷或将其提交到仓库。

默认轻量模式使用本地检索与规则功能，不内置生成模型。需要 BGE 时在 PowerShell 设置 $env:NEURAL='1' 后重新执行启动命令，需要联网下载权重。Docker 内的回环地址不连接宿主机 Ollama。原单机入口仍为单用户。docker compose down 保留账号和知识库，删除 private 卷会清空数据。

模拟面试 → 项目知识库 → 导入后保存到账号。每账号保留一个项目，读取后可使用网页检索。POST /api/project 的 search 操作按 query 对已存文本执行 BM25；语义按钮调用 /api/semantic。两者均使用 Redis。

服务端只用认证身份选择目录，所有用户输入的身份字段均忽略。单进程按账号串行更新，SQLite 和 FAISS 路径独立。Redis 不映射宿主端口，按账号、查询和资料快照隔离；命中不复用生成答案。缓存保留片段最多 300 秒，修改后旧内容不参与新快照查询，删除后旧向量按 SEMANTIC.md 延迟清理。Redis 运行中断开时绕过缓存。适用于小型可信本机部署，不提供 TLS、配额或分布式写锁。

## 自动验证

Actions → Neural retrieval。EX8787_RAGAS=1 运行 semantic_eval.py 导出 ranking.json，按 workflow 的隔离环境执行 ragas_report.py。对 30 道有标注题的真实重排前三结果运行 RAGAS ID 精确率与召回率，空结果计零。无答案题另看 Empty。指标评价检索，不计生成忠实度。

压力测试仅限 CI 临时卷，会覆盖测试账号数据。pressure.py 在容器内通过 HTTP 交替访问两个账号，覆盖错密、同名替换、删除隔离和 Redis 命中，按 1/8/16 并发各 160 次，报告吞吐量及延迟。测试已保存项目的 BM25 search 接口。数据集很小，不代表神经推理吞吐量。

## 工作流和权限

进入首页的「智能工作流」或 /workspace。NoteTrace 使用本账号的已导入资料，RoleLens 使用本账号最后保存的项目（BM25）。LangGraph 编排检索、撰写、核验。默认流式摘录；启用 AI 后使用独立生成和审校提示，逐段显示草稿。核验节点通过 MCP stdio 调用 check_evidence，只传草稿和命中片段，未命中直接结束。风险提示不能保证事实正确。离开页面不保存草稿。

PowerShell 启用容器内模型（只供工作流，首次下载需要网络）：

~~~powershell
$env:USE_OLLAMA="1"
docker compose --profile ai up -d --build --wait
docker compose --profile ai exec ollama ollama pull qwen2.5:1.5b
~~~

原 Basic 登录用于浏览器、原 API 和 POST /api/token 换取 15 分钟 JWT。工作台只在内存存储令牌，POST /api/stream 需要 Bearer，使用 JSON 字段 q。服务重启或角色调整会使旧令牌失效。首个账号（默认 alice）管理角色，其他账号默认为编辑。工作台下方可以为其他账号设置只读、编辑或管理员；管理员也只能检索自己的资料。只读账号可以查看自己的资料、使用工作流，不能写入问答历史。角色保存在数据卷 roles.json，采用单服务进程。

Grafana 只读面板 http://127.0.0.1:3102/d/kb 使用内部 Prometheus。所有本机用户都能看到聚合指标，不记录查询、账号或令牌为标签。首次采样需等待；没有工作流时相应曲线为空。

Actions 使用隔离测试账号和三道英文合成题，以实际 SSE 草稿和引用作为 RAGAS Faithfulness 输入。Qwen 1.5B 生成，3B 判断支持度。仅用于回归观察，不能代表真实中文业务准确率。
