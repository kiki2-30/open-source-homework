# 知问 · 多格式智能知识库问答平台（作业提交说明）

> **开源仓库地址：<https://github.com/kiki2-30/open-source-homework>**
>
> 本文档是作业提交用的 README 说明，内容自包含；仓库根目录的 `README.md` 提供更详细的工程说明。

## 一、作业信息

| 项目 | 内容 |
| --- | --- |
| 作业题目 | 基于 LangChain 框架、在线大模型或离线大模型，开发一款智能应用 |
| 应用名称 | 知问（Zhiwen）——多格式智能知识库问答平台 |
| 开源仓库 | <https://github.com/kiki2-30/open-source-homework> |
| 技术栈 | LangChain + FastAPI + Chroma + SQLite + 原生 HTML/CSS/JS |
| 姓名 / 学号 | （提交前请填写） |
| 提交日期 | 2026-11-26 |

## 二、作业要求对照表

| 作业要求 | 完成情况 | 对应实现位置 |
| --- | --- | --- |
| 基于 LangChain 框架开发 | 文档加载、文本切分、Embeddings、向量检索、对话模型全部使用 LangChain 官方接口，未直接调用底层 SDK | `app/knowledge.py` |
| 使用在线大模型 | 支持 OpenAI 及任何 OpenAI 兼容接口（`ChatOpenAI` + `OpenAIEmbeddings`） | `LLM_PROVIDER=openai` |
| 使用离线大模型 | 支持 Ollama 本地部署（`ChatOllama` + `OllamaEmbeddings`），完全离线可跑 | `LLM_PROVIDER=ollama` |
| 开发一款智能应用 | 多知识库 RAG 问答系统，含文档管理、流式问答、引用溯源、评测工作台与 Web 界面 | `app/`、`app/static/` |
| 提交 README 文档说明 | 本文档（Word 版见 `docs/submission/作业提交-README.docx`） | `docs/submission/` |
| 附带开源仓库链接 | 见文首链接，仓库已包含完整源码、测试、Docker 与 CI 配置 | GitHub |

## 三、项目简介

**知问** 是一个基于 **LangChain** 的检索增强生成（RAG）智能应用。用户可以创建多个相互隔离的知识库，上传 PDF、Word、Markdown、TXT 资料，系统自动完成解析、切分、向量化与索引，随后即可用自然语言提问，并得到**带原文片段和文档来源标注**的回答。

相比"上传文件 + 调用一次大模型"的简单 Demo，本项目补齐了智能应用落地所需的完整链路：多轮对话记忆、流式输出、三种检索策略、答案与来源质量评测、失败重试、数据持久化、容器化部署与持续集成。

## 四、技术选型

| 层次 | 选型 | 说明 |
| --- | --- | --- |
| 大模型编排 | LangChain（langchain-core / langchain-chroma / langchain-text-splitters） | 统一的模型、Embeddings 与检索抽象 |
| 在线模型 | OpenAI `gpt-4o-mini` + `text-embedding-3-small` | 也可指向任意 OpenAI 兼容服务 |
| 离线模型 | Ollama `qwen2.5:7b` + `nomic-embed-text` | 本机离线运行，无需 API Key |
| 向量数据库 | Chroma | 按知识库隔离 collection，持久化到磁盘 |
| 关系数据库 | SQLite（WAL） | 知识库、文档、会话、消息、流水线、评测数据 |
| Web 框架 | FastAPI + Uvicorn | REST API、SSE 流式响应、自动 OpenAPI 文档 |
| 前端 | 原生 HTML / CSS / JavaScript | 零构建依赖的单页工作台 |
| 质量保障 | unittest、Ruff、Prettier、GitHub Actions、Docker Compose | 29 个测试用例 + 静态检查 + 双 Python 版本 CI |

## 五、系统架构

```text
浏览器（原生 HTML / CSS / JavaScript）
        │ REST / multipart / SSE
        ▼
FastAPI（请求 ID + 耗时中间件、分页、统一异常处理）
   │
   ├── SQLite（WAL + 外键 + 索引 + schema 迁移）
   ├── LangChain 文档解析与 RecursiveCharacterTextSplitter
   ├── LangChain Embeddings ── Ollama / OpenAI 兼容 API
   ├── Chroma 向量库（按知识库隔离、持久化）
   ├── 检索层（similarity / MMR / hybrid + 分数阈值 + 去重）
   ├── LangChain Chat Model（检索上下文 + 会话历史 + 来源编号提示词）
   └── 批量评测服务（答案命中 + 来源排序 + 延迟指标）
```

一次问答的完整数据流：

1. 上传文件，按扩展名选择 PDF（逐页抽取）/ DOCX / UTF-8 文本解析器，并按 SHA-256 判断是否重复资料；
2. 使用 `RecursiveCharacterTextSplitter` 切分，保留文件名、知识库 ID、文档 ID、页码等元数据；
3. 调用 Embeddings 生成向量，写入该知识库独立的 Chroma collection；写入失败时回滚残留向量；
4. 用户提问后选择相似度 / MMR / 混合检索，取 Top-K 片段并做阈值过滤与重复片段去重；
5. 将片段编号、最近若干轮对话历史与当前问题组装为提示词，模型输出带 `[1]`、`[2]` 标注的回答；
6. 回答、引用片段与会话记录写入 SQLite，流式接口在生成过程中实时下发 token。

## 六、核心功能与实现

| 功能 | 实现要点 | 如何验证 |
| --- | --- | --- |
| 多格式文档导入 | 支持 `.pdf` `.docx` `.md` `.markdown` `.txt`，单文件 ≤ 25 MB，按内容哈希去重 | 上传同一文件两次，状态显示 `duplicate` 且不重复建索引 |
| 文档处理流水线 | 解析 → 切分 → 向量化 → 入库，每一步记录 `pipeline_runs`，失败可追溯 | "处理流水线"标签页查看阶段、状态与耗时 |
| 多轮对话记忆 | 自动回放同一会话最近 `HISTORY_TURNS`（默认 4）轮问答 | 先问"退款期限是多久"，再问"那需要什么材料"，指代可正确解析 |
| SSE 流式回答 | `/api/ask/stream` 依次推送 `sources` → `token`* → `done` | 浏览器中回答逐字出现，光标闪烁 |
| 三种检索策略 | 相似度 Top-K、MMR 多样性、混合检索（向量 0.7 + 关键词重合度 0.3） | 同一问题切换策略，对比来源排名与分数 |
| 引用溯源 | 返回引用编号、文件名、页码、原文片段、相关度分数 | 回答下方"参考来源"卡片 |
| 检索质量评测 | 单题与批量评测（≤ 25 题），计算答案命中率、来源命中率、Precision@K、Recall@K、MRR、平均延迟 | "问答评测"标签页导入 `examples/evaluation/refund-policy.jsonl` |
| 知识库运维 | 重命名、统计概览、文档详情、失败文档重新索引、级联删除 | 资料行中"重新索引"按钮、`GET /api/knowledge-bases/{id}/stats` |

## 七、运行方式

### 方式一：在线模型（OpenAI 或兼容接口）

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

编辑 `.env`：

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=你的密钥
OPENAI_CHAT_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
# 可选：兼容服务地址
# OPENAI_BASE_URL=https://your-compatible-endpoint/v1
```

### 方式二：离线模型（Ollama）

```bash
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

保持 `.env` 中的默认配置（`LLM_PROVIDER=ollama`）即可，无需联网调用模型。

### 启动

```bash
uvicorn app.main:app --reload --env-file .env
```

浏览器打开 <http://127.0.0.1:8000> 使用界面，或打开 <http://127.0.0.1:8000/docs> 查看自动生成的 API 文档。

### 方式三：Docker Compose（应用 + Ollama 一键启动）

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec ollama ollama pull qwen2.5:7b
docker compose exec ollama ollama pull nomic-embed-text
```

## 八、五分钟演示路径

1. 创建名为"退款政策"的知识库；
2. 上传示例资料 `examples/documents/refund-policy.md`；
3. 在"智能问答"中提问"退款期限是多久？"，观察流式回答与引用来源；
4. 追问"那需要准备什么材料？"，验证多轮上下文；
5. 切到"问答评测"，导入 `examples/evaluation/refund-policy.jsonl`，分别用 `similarity` 与 `hybrid` 跑一次批量评测，对比 Recall@K 与 MRR。

## 九、测试与评测

```bash
python -m unittest discover -s tests -v     # 29 个用例，全部通过
ruff check app tests                        # 代码规范
npm ci && npm run check                     # 前端语法与格式
```

测试使用 `FakeEmbeddings` 与 `FakeListChatModel` 模拟模型，**无需联网或 API Key** 即可完整跑通上传 → 检索 → 引用 → 评测链路，覆盖多轮记忆、SSE 事件序列、内容去重、重新索引、旧库迁移、检索策略排序等场景。

批量评测在**文件级别**计算来源指标，指标口径说明与已知局限见仓库 README 的"当前边界与后续增强"一节。

## 十、工程实践

- **数据层**：SQLite 启用 WAL 与 busy timeout，8 个查询索引，`PRAGMA user_version` 增量迁移，旧库启动时原地升级；
- **可观测性**：每个响应带 `X-Request-ID` 与 `X-Process-Time-Ms`，`/api/health` 探活数据库并返回版本与规模；
- **接口规范**：列表接口统一 `limit` / `offset` 分页并返回 `X-Total-Count` 等响应头，错误统一为 JSON；
- **交付**：`Dockerfile`（非 root 用户 + 健康检查）、`docker-compose.yml`、GitHub Actions 在 Python 3.11 / 3.13 上跑测试与静态检查。

## 十一、已知边界

- 扫描版 PDF 需要 OCR，当前使用 PyPDF 文本抽取；
- 混合检索的关键词部分为中英文 token 重合度，尚未引入 BM25 或交叉编码器重排序；
- 流式回答断线后不续传，也不支持中途取消；
- 面向生产部署还需补充用户认证、异步任务队列、限流与备份恢复。

## 附：目录结构

```text
app/
├── api/                     # 按知识库、会话、操作、评测拆分的 FastAPI 路由
├── static/                  # 原生前端工作台
├── knowledge.py             # 解析、切分、检索策略与流式生成
├── main.py                  # 生命周期、中间件、健康检查
└── store.py                 # SQLite schema、迁移与统计查询
tests/                       # 29 个单元 / 集成测试
examples/                    # 可直接上传的示例文档与评测集
docs/submission/             # 作业提交材料（本文档及 Word 版）
```
