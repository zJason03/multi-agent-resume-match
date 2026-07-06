from __future__ import annotations

import re
import time
from collections import Counter
from dataclasses import dataclass
from typing import Any

from app.llm import LLMClient
from app.schemas import AgentStep, AnalyzeResponse, MatchScore


TECH_KEYWORDS = [
    "Python", "FastAPI", "LangChain", "LangGraph", "RAG", "Agent", "多 Agent",
    "OpenAI", "大模型", "Prompt", "Tool Calling", "Function Calling", "Memory",
    "向量数据库", "FAISS", "Milvus", "Chroma", "Redis", "MySQL", "PostgreSQL",
    "Vue", "Vue3", "React", "JavaScript", "TypeScript", "Docker", "Git",
    "RESTful", "API", "检索增强", "文档解析", "工作流", "评分", "Rerank",
    "Embedding", "知识库", "简历优化", "岗位匹配", "NLP", "异步", "日志",
]

SOFT_KEYWORDS = ["沟通", "协作", "学习能力", "项目经验", "工程化", "落地", "业务理解", "问题排查"]


def _now_ms() -> int:
    return int(time.perf_counter() * 1000)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _contains(text: str, keyword: str) -> bool:
    if re.search(r"[\u4e00-\u9fff]", keyword):
        return keyword.lower() in text.lower()
    return re.search(rf"(?<![A-Za-z]){re.escape(keyword)}(?![A-Za-z])", text, re.I) is not None


def _keyword_hits(text: str, keywords: list[str]) -> list[str]:
    return [keyword for keyword in keywords if _contains(text, keyword)]


def _extract_lines(text: str, markers: list[str], limit: int = 8) -> list[str]:
    lines = [line.strip(" -•\t") for line in text.splitlines() if line.strip()]
    matched = []
    for line in lines:
        if any(marker.lower() in line.lower() for marker in markers):
            matched.append(line)
    return matched[:limit]


def _top_terms(text: str, limit: int = 16) -> list[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9+#.]{1,}|[\u4e00-\u9fff]{2,}", text)
    stop = {"负责", "熟悉", "使用", "相关", "岗位", "能力", "项目", "经验", "开发", "系统", "平台"}
    counter = Counter(token for token in tokens if token not in stop)
    return [term for term, _ in counter.most_common(limit)]


@dataclass
class AgentContext:
    resume_text: str
    job_description: str
    candidate_name: str
    target_position: str
    use_llm: bool
    llm: LLMClient


class BaseAgent:
    name = "BaseAgent"

    def run_with_step(self, context: AgentContext, state: dict[str, Any]) -> AgentStep:
        start = _now_ms()
        summary = self.run(context, state)
        return AgentStep(
            agent=self.name,
            status="done",
            summary=summary,
            duration_ms=max(1, _now_ms() - start),
        )

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        raise NotImplementedError


class ResumeParserAgent(BaseAgent):
    name = "ResumeParserAgent"

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        text = context.resume_text
        skills = _keyword_hits(text, TECH_KEYWORDS + SOFT_KEYWORDS)
        projects = _extract_lines(text, ["项目", "Agent", "RAG", "系统", "平台", "工作流"], limit=10)
        education = _extract_lines(text, ["本科", "大学", "学院", "专业", "网络空间安全", "计算机"], limit=5)
        profile = {
            "skills": skills,
            "projects": projects,
            "education": education,
            "high_frequency_terms": _top_terms(text),
            "summary": f"识别到 {len(skills)} 个技能关键词、{len(projects)} 条项目相关描述。",
        }
        state["resume_profile"] = profile
        return profile["summary"]


class JobParserAgent(BaseAgent):
    name = "JobParserAgent"

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        jd = context.job_description
        required_keywords = _keyword_hits(jd, TECH_KEYWORDS + SOFT_KEYWORDS)
        responsibilities = _extract_lines(jd, ["负责", "参与", "建设", "优化", "开发", "实现", "设计"], limit=10)
        hard_requirements = _extract_lines(jd, ["要求", "熟悉", "掌握", "具备", "本科", "经验"], limit=10)
        profile = {
            "required_keywords": required_keywords,
            "responsibilities": responsibilities,
            "hard_requirements": hard_requirements,
            "high_frequency_terms": _top_terms(jd),
            "summary": f"岗位侧识别到 {len(required_keywords)} 个核心关键词、{len(hard_requirements)} 条要求。",
        }
        state["job_profile"] = profile
        return profile["summary"]


class MatchScoringAgent(BaseAgent):
    name = "MatchScoringAgent"

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        resume_profile = state["resume_profile"]
        job_profile = state["job_profile"]
        required = job_profile["required_keywords"]
        matched = [keyword for keyword in required if keyword in resume_profile["skills"]]
        missing = [keyword for keyword in required if keyword not in matched]

        coverage = int(round(len(matched) / max(1, len(required)) * 100))
        project_score = min(95, 45 + len(resume_profile["projects"]) * 8 + len(matched) * 2)
        skill_score = min(95, 35 + coverage // 2 + len(resume_profile["skills"]))
        education_score = 82 if resume_profile["education"] else 65
        overall = int(round(skill_score * 0.42 + project_score * 0.38 + education_score * 0.1 + coverage * 0.1))

        risks = []
        if coverage < 60:
            risks.append("岗位关键词覆盖不足，需要在技能栈和项目经历中补充 JD 高频词。")
        if not any("Agent" in item or "RAG" in item or "工作流" in item for item in resume_profile["projects"]):
            risks.append("项目描述中 AI Agent / RAG / 工作流信号不够突出。")
        if len(resume_profile["projects"]) < 2:
            risks.append("项目经历数量偏少，建议补充系统架构、接口、异常处理和可视化成果。")
        if not risks:
            risks.append("整体匹配度较好，重点把项目成果改写得更量化。")

        state["match_score"] = MatchScore(
            overall=overall,
            skill=skill_score,
            project=project_score,
            education=education_score,
            keyword_coverage=coverage,
        )
        state["matched_keywords"] = matched
        state["missing_keywords"] = missing[:12]
        state["risks"] = risks
        return f"综合匹配分 {overall}，关键词覆盖率 {coverage}%。"


class ResumeRewriteAgent(BaseAgent):
    name = "ResumeRewriteAgent"

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        matched = state["matched_keywords"]
        missing = state["missing_keywords"]
        project_keywords = matched[:6] + missing[:4]
        local_rewrite = {
            "profile_summary": (
                f"{context.candidate_name}，方向聚焦 {context.target_position}，具备 "
                f"{'、'.join((matched or TECH_KEYWORDS[:5])[:6])} 等项目实践，能够完成从需求分析、"
                "Agent 工作流设计、接口开发到前端可视化的完整闭环。"
            ),
            "skill_rewrite": [
                f"熟悉 {'、'.join((matched or TECH_KEYWORDS[:6])[:8])}，能够结合岗位 JD 完成技术选型与功能拆解。",
                "掌握 FastAPI 接口开发、文件解析、异常兜底、日志记录和前后端联调，具备 Demo 到项目化交付能力。",
                "了解 Prompt 设计、工具调用、多 Agent 编排和 RAG 检索增强，能围绕业务流程搭建可演示应用。",
            ],
            "project_rewrite": [
                (
                    "多 Agent 简历优化与岗位匹配工作流平台：设计岗位解析、简历诊断、匹配评分、简历改写、"
                    "HR 话术和面试题生成等多个 Agent，由 Supervisor 统一调度，前端可视化展示执行链路和评分结果。"
                ),
                (
                    f"围绕岗位关键词 {'、'.join(project_keywords[:8])} 建立规则评分与 LLM 增强双路径，"
                    "在模型不可用时自动降级为本地分析，提升系统稳定性和演示可控性。"
                ),
            ],
        }

        if context.use_llm and context.llm.available:
            prompt = (
                "请基于以下简历、岗位JD和本地分析结果，生成 JSON，字段包含 "
                "profile_summary, skill_rewrite(list), project_rewrite(list)。"
                f"\n简历：{context.resume_text[:3500]}"
                f"\n岗位JD：{context.job_description[:2500]}"
                f"\n本地分析：{local_rewrite}"
            )
            llm_result = context.llm.complete_json("你是资深 AI Agent 岗位简历优化顾问，只返回 JSON。", prompt)
            if llm_result:
                local_rewrite.update({key: value for key, value in llm_result.items() if key in local_rewrite})
                state["llm_used"] = True

        state["rewrite"] = local_rewrite
        return "已生成岗位定制版个人摘要、技能描述和项目经历。"


class GreetingAgent(BaseAgent):
    name = "GreetingAgent"

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        score = state["match_score"].overall
        keywords = "、".join((state["matched_keywords"] or TECH_KEYWORDS[:5])[:6])
        greetings = {
            "boss": (
                f"您好，我是{context.candidate_name}，方向聚焦 {context.target_position}。我做过企业知识库 RAG "
                f"智能问答 Agent 和多 Agent 简历优化与岗位匹配平台，熟悉 {keywords}。项目不是简单调 API，"
                f"而是包含工作流编排、评分逻辑、异常兜底和前端可视化，和贵司岗位匹配度约 {score} 分，想和您进一步沟通。"
            ),
            "email": (
                f"您好，我是{context.candidate_name}，应聘 {context.target_position}。我的项目经历集中在 AI Agent、"
                "RAG 和大模型应用工程化，能够独立完成后端 API、多 Agent 流程编排、Prompt 设计和可视化演示。"
                "附件/简历中包含完整项目说明，期待获得一次面试沟通机会。"
            ),
            "campus": (
                f"您好，我是{context.candidate_name}，希望投递贵司 {context.target_position} 相关校招/实习岗位。"
                "我有可运行的 RAG 问答 Agent 与多 Agent 岗位匹配平台项目，能展示从需求拆解到工程实现的完整能力，期待交流。"
            ),
        }
        state["greetings"] = greetings
        return "已生成 Boss 直聘、邮件和校招三种打招呼语。"


class InterviewAgent(BaseAgent):
    name = "InterviewAgent"

    def run(self, context: AgentContext, state: dict[str, Any]) -> str:
        missing = state["missing_keywords"]
        matched = state["matched_keywords"]
        questions = [
            "请介绍你做过的多 Agent 项目，Supervisor 如何调度各 Agent？",
            "如果 LLM 接口不可用，你的系统如何降级并保证用户仍能看到结果？",
            "RAG 系统中文档解析、切片、召回、Rerank 和生成分别解决什么问题？",
            "如何根据岗位 JD 自动计算简历匹配度？评分维度如何设计？",
            "你如何设计 Prompt，让模型输出稳定的结构化结果？",
        ]
        if missing:
            questions.append(f"JD 中提到 {'、'.join(missing[:3])}，你会如何快速补齐相关能力？")
        preparation = [
            f"准备 1 分钟项目介绍，突出 {'、'.join((matched or TECH_KEYWORDS[:4])[:4])}。",
            "准备系统架构图：输入层、Agent 编排层、LLM/规则分析层、结果展示层。",
            "准备故障排查案例：API Key、代理、模型不可用、文件解析失败、前端接口联调。",
        ]
        state["interview"] = {"questions": questions, "preparation": preparation}
        return f"已生成 {len(questions)} 道面试题和 {len(preparation)} 条准备建议。"


class SupervisorAgent:
    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.agents: list[BaseAgent] = [
            ResumeParserAgent(),
            JobParserAgent(),
            MatchScoringAgent(),
            ResumeRewriteAgent(),
            GreetingAgent(),
            InterviewAgent(),
        ]

    def run(
        self,
        resume_text: str,
        job_description: str,
        candidate_name: str,
        target_position: str,
        use_llm: bool = True,
    ) -> AnalyzeResponse:
        context = AgentContext(
            resume_text=_normalize(resume_text),
            job_description=_normalize(job_description),
            candidate_name=candidate_name,
            target_position=target_position,
            use_llm=use_llm,
            llm=self.llm,
        )
        state: dict[str, Any] = {"llm_used": False}
        steps = [agent.run_with_step(context, state) for agent in self.agents]

        fallback_used = not state["llm_used"]
        final_report = self._build_report(context, state, fallback_used)
        return AnalyzeResponse(
            fallback_used=fallback_used,
            llm_used=state["llm_used"],
            candidate_name=candidate_name,
            target_position=target_position,
            steps=steps,
            resume_profile=state["resume_profile"],
            job_profile=state["job_profile"],
            match_score=state["match_score"],
            matched_keywords=state["matched_keywords"],
            missing_keywords=state["missing_keywords"],
            risks=state["risks"],
            rewrite=state["rewrite"],
            greetings=state["greetings"],
            interview=state["interview"],
            final_report=final_report,
        )

    def _build_report(self, context: AgentContext, state: dict[str, Any], fallback_used: bool) -> str:
        mode = "本地规则兜底" if fallback_used else "LLM 增强"
        score = state["match_score"]
        matched = "、".join(state["matched_keywords"][:10]) or "暂无明显命中"
        missing = "、".join(state["missing_keywords"][:10]) or "暂无明显缺口"
        return (
            f"分析模式：{mode}\n"
            f"候选人：{context.candidate_name}\n"
            f"目标岗位：{context.target_position}\n"
            f"综合匹配分：{score.overall}/100\n"
            f"技能匹配：{score.skill}/100，项目匹配：{score.project}/100，关键词覆盖：{score.keyword_coverage}%\n"
            f"已命中关键词：{matched}\n"
            f"建议补齐关键词：{missing}\n"
            f"核心建议：{state['risks'][0]}"
        )
