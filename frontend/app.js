const $ = (id) => document.getElementById(id);

const state = {
  lastReport: "",
};

const ALLOWED_RESUME_EXTENSIONS = new Set(["pdf", "docx"]);
const ALLOWED_RESUME_TYPES = new Set([
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/octet-stream",
]);

function isAllowedResumeFile(file) {
  const extension = (file.name.split(".").pop() || "").toLowerCase();
  return ALLOWED_RESUME_EXTENSIONS.has(extension) || ALLOWED_RESUME_TYPES.has(file.type);
}

function setStatus(text) {
  $("statusText").textContent = text;
}

function tags(container, items) {
  container.innerHTML = "";
  if (!items || items.length === 0) {
    const span = document.createElement("span");
    span.className = "tag";
    span.textContent = "暂无";
    container.appendChild(span);
    return;
  }
  items.forEach((item) => {
    const span = document.createElement("span");
    span.className = "tag";
    span.textContent = item;
    container.appendChild(span);
  });
}

function list(container, items) {
  container.innerHTML = "";
  (items || []).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    container.appendChild(li);
  });
}

function paragraph(text) {
  const p = document.createElement("p");
  p.textContent = text;
  return p;
}

function renderRewrite(data) {
  const box = $("rewriteBox");
  box.innerHTML = "";
  box.appendChild(paragraph(`个人摘要：${data.profile_summary || ""}`));
  box.appendChild(paragraph("技能描述："));
  (data.skill_rewrite || []).forEach((item) => box.appendChild(paragraph(`- ${item}`)));
  box.appendChild(paragraph("项目经历："));
  (data.project_rewrite || []).forEach((item) => box.appendChild(paragraph(`- ${item}`)));
}

function renderGreetings(data) {
  const box = $("greetingsBox");
  box.innerHTML = "";
  Object.entries(data || {}).forEach(([key, value]) => {
    const label = { boss: "Boss 直聘", email: "邮件", campus: "校招" }[key] || key;
    box.appendChild(paragraph(`${label}：${value}`));
  });
}

function renderInterview(data) {
  const box = $("interviewBox");
  box.innerHTML = "";
  box.appendChild(paragraph("面试题："));
  (data.questions || []).forEach((item) => box.appendChild(paragraph(`- ${item}`)));
  box.appendChild(paragraph("准备建议："));
  (data.preparation || []).forEach((item) => box.appendChild(paragraph(`- ${item}`)));
}

function renderFlow(steps) {
  const flow = $("agentFlow");
  flow.innerHTML = "";
  (steps || []).forEach((step) => {
    const item = document.createElement("div");
    item.className = "agent-step";
    item.innerHTML = `<strong>${step.agent}</strong><span>${step.summary}<br>${step.duration_ms} ms</span>`;
    flow.appendChild(item);
  });
}

function renderResult(data) {
  $("overallScore").textContent = data.match_score.overall;
  $("skillScore").textContent = data.match_score.skill;
  $("projectScore").textContent = data.match_score.project;
  $("coverageScore").textContent = `${data.match_score.keyword_coverage}%`;
  $("modeText").textContent = data.fallback_used ? "本地规则兜底模式" : "LLM 增强模式";
  renderFlow(data.steps);
  tags($("matchedKeywords"), data.matched_keywords);
  tags($("missingKeywords"), data.missing_keywords);
  list($("riskList"), data.risks);
  renderRewrite(data.rewrite);
  renderGreetings(data.greetings);
  renderInterview(data.interview);
  $("finalReport").textContent = data.final_report;
  state.lastReport = data.final_report;
}

async function runAnalyze() {
  const payload = {
    resume_text: $("resumeText").value,
    job_description: $("jobText").value,
    candidate_name: $("candidateName").value,
    target_position: $("targetPosition").value,
    use_llm: $("useLlm").checked,
  };
  if (payload.resume_text.trim().length < 20 || payload.job_description.trim().length < 20) {
    setStatus("请先填写简历和岗位 JD");
    return;
  }
  $("runButton").disabled = true;
  setStatus("多 Agent 正在分析");
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "分析失败");
    }
    const data = await response.json();
    renderResult(data);
    setStatus("分析完成");
  } catch (error) {
    setStatus(error.message);
  } finally {
    $("runButton").disabled = false;
  }
}

async function uploadResume(file) {
  if (!isAllowedResumeFile(file)) {
    throw new Error("仅支持 .pdf / .docx 文件");
  }
  if (file.size === 0) {
    throw new Error("文件为空，请重新选择 .pdf / .docx 文件");
  }
  const form = new FormData();
  form.append("file", file);
  setStatus("正在解析简历文件");
  const response = await fetch("/api/upload-resume", { method: "POST", body: form });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "上传失败");
  }
  const data = await response.json();
  $("resumeText").value = data.content;
  setStatus(`已解析 ${data.filename}`);
}

$("runButton").addEventListener("click", runAnalyze);
$("copyReport").addEventListener("click", async () => {
  await navigator.clipboard.writeText(state.lastReport || $("finalReport").textContent || "");
  setStatus("报告已复制");
});
$("resumeFile").addEventListener("change", async (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  try {
    await uploadResume(file);
  } catch (error) {
    setStatus(error.message);
  } finally {
    event.target.value = "";
  }
});




