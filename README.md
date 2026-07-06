# Multi-Agent Resume Match Platform

<p align="center">
  <strong>面向求职场景的多 Agent 简历优化与岗位匹配工作流平台</strong>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white" />
  <img alt="Frontend" src="https://img.shields.io/badge/Frontend-HTML%20%2F%20CSS%20%2F%20JS-F7DF1E?style=flat-square&logo=javascript&logoColor=black" />
  <img alt="LLM" src="https://img.shields.io/badge/LLM-OpenAI%20Compatible-412991?style=flat-square" />
</p>

这是一个完整的 AI Agent 工程化 Demo。系统通过多个 Agent 协作完成岗位 JD 解析、简历诊断、匹配评分、简历改写、HR 打招呼语生成和面试题准备，并提供可视化前端用于演示完整工作流。

项目适合展示：

- 多 Agent 工作流设计与编排能力
- FastAPI 后端工程化能力
- LLM 增强与本地规则兜底能力
- 文件上传解析与前后端联调能力
- 面向求职场景的产品化 Demo 落地能力

## 目录

- [核心功能](#核心功能)
- [技术栈](#技术栈)
- [工作流架构](#工作流架构)
- [项目结构](#项目结构)
- [快速启动](#快速启动)
- [环境变量](#环境变量)
- [API 文档](#api-文档)
- [隐私与安全](#隐私与安全)
- [可扩展方向](#可扩展方向)

## 核心功能

| 模块 | 说明 |
| --- | --- |
| 简历解析 | 支持粘贴简历文本，也支持上传 `.pdf` / `.docx` 文件并解析文本 |
| 岗位解析 | 提取岗位 JD 中的职责、技能关键词、硬性要求和偏好项 |
| 匹配评分 | 输出综合匹配分、技能匹配分、项目匹配分和关键词覆盖率 |
| 简历改写 | 根据岗位要求重写个人摘要、技能描述和项目经历 |
| 招呼语生成 | 生成 Boss 直聘、邮件、校招等不同场景的沟通话术 |
| 面试准备 | 生成针对岗位的面试题和准备建议 |
| 可视化报告 | 展示 Agent 执行链路、关键词命中、风险建议和最终报告 |

## 技术栈

| 层级 | 技术 |
| --- | --- |
| Backend | FastAPI, Pydantic, Uvicorn |
| Agent Workflow | 自定义 Agent 编排与 Supervisor 调度 |
| LLM Client | OpenAI Compatible API |
| File Parsing | pypdf, python-docx |
| Frontend | HTML, CSS, JavaScript |
| Config | python-dotenv, pydantic-settings |

## 工作流架构

```mermaid
flowchart LR
    A["简历文本 / 上传文件"] --> S["SupervisorAgent"]
    B["岗位 JD"] --> S
    S --> R["ResumeParserAgent"]
    S --> J["JobParserAgent"]
    R --> M["MatchScoringAgent"]
    J --> M
    M --> W["ResumeRewriteAgent"]
    W --> G["GreetingAgent"]
    W --> I["InterviewAgent"]
    G --> O["可视化报告"]
    I --> O
```

每个 Agent 只负责一个清晰职责，最终由 `SupervisorAgent` 统一调度并聚合结果。

## 项目结构

```text
.
├── app/
│   ├── agents.py            # Agent 定义与工作流编排
│   ├── config.py            # 环境变量配置
│   ├── document_loader.py   # PDF / DOCX 上传解析
│   ├── llm.py               # OpenAI 兼容模型调用封装
│   ├── main.py              # FastAPI 路由
│   ├── schemas.py           # 请求 / 响应数据模型
│   └── server.py            # ASGI 入口
├── frontend/
│   ├── index.html           # 页面结构
│   ├── app.js               # 前端交互逻辑
│   └── styles.css           # 页面样式
├── .env.example             # 环境变量模板
├── .gitignore
├── README.md
└── requirements.txt
```

## 快速启动

### 1. 安装依赖

```powershell
python -m pip install -r requirements.txt
```

### 2. 创建环境变量文件

```powershell
copy .env.example .env
```

如果暂时没有模型 API Key，也可以先不填写，系统会使用本地规则兜底分析。

### 3. 启动服务

```powershell
python -m uvicorn app.server:app --host 0.0.0.0 --port 8002
```

启动后访问：

- 前端页面：http://localhost:8002
- 健康检查：http://localhost:8002/api/health

## 环境变量

`.env.example` 使用通用 OpenAI 兼容配置：

```env
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
LLM_ENABLED=true
```

说明：

- `OPENAI_API_KEY`：模型服务 API Key，本地 `.env` 文件不要提交到 GitHub。
- `OPENAI_BASE_URL`：OpenAI 兼容接口地址。
- `OPENAI_MODEL`：模型名称，可替换为你的服务商支持的模型。
- `LLM_ENABLED`：是否启用 LLM 增强；关闭后走本地规则兜底。

## API 文档

### `GET /api/health`

返回服务状态、模型配置状态和当前模型名称。

### `POST /api/upload-resume`

上传 `.pdf` 或 `.docx` 简历文件，并返回解析出的文本。

### `POST /api/analyze`

请求示例：

```json
{
  "resume_text": "简历文本",
  "job_description": "岗位 JD",
  "candidate_name": "",
  "target_position": "",
  "use_llm": true
}
```

返回内容包括：

- 匹配评分
- Agent 执行步骤
- 命中关键词与缺失关键词
- 风险与优化建议
- 简历改写结果
- HR 打招呼语
- 面试准备建议
- 最终分析报告

## 隐私与安全

- `.env` 已加入 `.gitignore`，请只在本地保存 API Key。
- 仓库不包含个人简历样例、手机号、邮箱、学校等私人信息。
- 上传文件只在请求过程中解析，不会写入仓库。
- 建议提交前执行一次敏感信息检查，确认不会提交密钥、私人联系方式或本机路径：

```powershell
git status --short --ignored
git grep -n "OPENAI_API_KEY\|password\|secret\|token" HEAD
```

## 可扩展方向

- 增加简历评分明细导出 PDF
- 接入向量检索，沉淀岗位 JD 与项目经历知识库
- 增加多模型对比与提示词版本管理
- 引入任务队列处理大文件解析
- 增加 Dockerfile 和 CI 检查流程

## 项目亮点总结

这个项目不是单纯的 Prompt Demo，而是一个覆盖文件解析、模型调用、Agent 编排、评分策略、前端可视化和本地兜底的完整应用闭环。它可以作为 AI Agent 工程能力、LLM 应用落地能力和求职场景产品思维的综合展示项目。
