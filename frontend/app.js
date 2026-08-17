/* ============ 工具函数 ============ */
const chatLog = document.getElementById("chat_log");
const chatInput = document.getElementById("chat_input");
const sendBtn = document.getElementById("send");

// 多轮对话状态：历史消息 + 最近一份报告（用于追问/闲聊）
let chatHistory = [];
let lastReport = null;

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
}[c]));

function scrollBottom() {
  chatLog.scrollTop = chatLog.scrollHeight;
}

/* ============ 资料面板：期望薪资 ============ */
const salarySelect = document.getElementById("expected_salary");
const salaryCustom = document.getElementById("expected_salary_custom");

salarySelect.addEventListener("change", () => {
  const custom = salarySelect.value === "custom";
  salaryCustom.classList.toggle("hidden", !custom);
  if (custom) salaryCustom.focus();
});

function getSalaryValue() {
  return salarySelect.value === "custom" ? salaryCustom.value.trim() : salarySelect.value;
}

/* ============ 资料面板：地址联想 ============ */
function setupAutocomplete(input, suggestList) {
  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    const kw = input.value.trim();
    if (!kw) {
      suggestList.classList.add("hidden");
      return;
    }
    timer = setTimeout(async () => {
      try {
        const res = await fetch("/api/place/suggest?keywords=" + encodeURIComponent(kw));
        const data = await res.json();
        renderSuggest(suggestList, input, data.tips || []);
      } catch (e) {
        suggestList.classList.add("hidden");
      }
    }, 300);
  });
  input.addEventListener("blur", () => {
    setTimeout(() => suggestList.classList.add("hidden"), 150);
  });
}

function renderSuggest(suggestList, input, tips) {
  suggestList.innerHTML = "";
  if (!tips.length) {
    suggestList.classList.add("hidden");
    return;
  }
  tips.forEach((t) => {
    const li = document.createElement("li");
    li.textContent = (t.district ? t.district + " " : "") + t.name + (t.address ? " · " + t.address : "");
    li.addEventListener("mousedown", (e) => {
      e.preventDefault();
      input.value = (t.district ? t.district + " " : "") + t.name;
      suggestList.classList.add("hidden");
    });
    suggestList.appendChild(li);
  });
  suggestList.classList.remove("hidden");
}

setupAutocomplete(document.getElementById("home_address"), document.getElementById("home_suggest"));
setupAutocomplete(document.getElementById("company_address"), document.getElementById("company_suggest"));

/* ============ 资料面板：文件上传解析 ============ */
function setupUpload(fileInput, btn, nameSpan, textarea) {
  btn.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", async () => {
    const file = fileInput.files[0];
    if (!file) return;
    nameSpan.textContent = "识别中：" + file.name + " …";
    btn.disabled = true;
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch("/api/parse/resume", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "识别失败");
      textarea.value = data.text;
      nameSpan.textContent = "已识别：" + file.name;
    } catch (err) {
      nameSpan.textContent = "识别失败：" + err.message;
    } finally {
      btn.disabled = false;
      fileInput.value = "";
    }
  });
}

setupUpload(
  document.getElementById("resume_file"),
  document.getElementById("resume_upload_btn"),
  document.getElementById("resume_file_name"),
  document.getElementById("resume")
);
setupUpload(
  document.getElementById("jd_file"),
  document.getElementById("jd_upload_btn"),
  document.getElementById("jd_file_name"),
  document.getElementById("jd")
);

/* ============ 资料面板开关 ============ */
const togglePanel = document.getElementById("toggle_panel");
const panel = document.getElementById("panel");
togglePanel.addEventListener("click", () => panel.classList.toggle("collapsed"));

/* ============ 聊天 ============ */
function collectContext() {
  return {
    company: document.getElementById("company").value.trim(),
    position: document.getElementById("position").value.trim(),
    jd: document.getElementById("jd").value.trim(),
    resume: document.getElementById("resume").value.trim(),
    expected_salary: getSalaryValue(),
    home_address: document.getElementById("home_address").value.trim(),
    company_address: document.getElementById("company_address").value.trim(),
  };
}

function appendUserMsg(text) {
  const row = document.createElement("div");
  row.className = "msg user";
  row.innerHTML = '<div class="bubble"></div>';
  row.querySelector(".bubble").textContent = text;
  chatLog.appendChild(row);
  scrollBottom();
}

function appendAgentContent() {
  const row = document.createElement("div");
  row.className = "msg agent";
  row.innerHTML = '<div class="avatar">AI</div><div class="content"></div>';
  chatLog.appendChild(row);
  scrollBottom();
  return row.querySelector(".content");
}

async function sendMessage() {
  const text = chatInput.value.trim();
  if (!text) return;
  appendUserMsg(text);
  chatHistory.push({ role: "user", content: text });
  chatInput.value = "";
  chatInput.style.height = "auto";
  sendBtn.disabled = true;

  const contentEl = appendAgentContent();

  // 每轮对话独立的轨迹状态
  let trajCard = null;
  let currentStep = null;
  let currentChatBubble = null;

  function appendBubble(text, cls) {
    const b = document.createElement("div");
    b.className = "bubble" + (cls ? " " + cls : "");
    b.textContent = text;
    contentEl.appendChild(b);
    scrollBottom();
  }

  function startChatBubble() {
    currentChatBubble = document.createElement("div");
    currentChatBubble.className = "bubble";
    contentEl.appendChild(currentChatBubble);
    scrollBottom();
  }

  function appendChatDelta(text) {
    if (currentChatBubble) {
      currentChatBubble.textContent += text;
      scrollBottom();
    }
  }

  function endChatBubble(content) {
    currentChatBubble = null;
    chatHistory.push({ role: "assistant", content });
  }

  function ensureTrajCard() {
    if (!trajCard) {
      trajCard = document.createElement("div");
      trajCard.className = "traj-card";
      contentEl.appendChild(trajCard);
    }
    return trajCard;
  }

  function addStep(name, thought) {
    ensureTrajCard();
    const step = document.createElement("div");
    step.className = "traj-step";
    step.innerHTML = `
      <div class="traj-head">
        <span class="traj-status"></span>
        <span class="traj-name"></span>
      </div>
      <div class="traj-thought"></div>
      <div class="traj-body"></div>
    `;
    step.querySelector(".traj-name").textContent = name;
    step.querySelector(".traj-thought").textContent = "思考：" + thought;
    trajCard.appendChild(step);
    currentStep = step;
    scrollBottom();
  }

  function addTool(name, args) {
    const div = document.createElement("div");
    div.className = "traj-tool";
    div.textContent = "调用 " + name + "：" + args;
    currentStep.querySelector(".traj-body").appendChild(div);
    scrollBottom();
  }

  function addResult(summary) {
    const div = document.createElement("div");
    div.className = "traj-result";
    div.textContent = "结果：" + summary;
    currentStep.querySelector(".traj-body").appendChild(div);
    scrollBottom();
  }

  function renderReportCard(r) {
    const conclusionClass = {
      "推荐投递": "recommend",
      "谨慎考虑": "caution",
      "不推荐": "reject",
    }[r.conclusion] || "caution";
    const list = (arr) =>
      (arr || []).length
        ? "<ul>" + arr.map((x) => `<li>${esc(x)}</li>`).join("") + "</ul>"
        : "<p>—</p>";
    const kv = (k, v) => `<p class="kv"><span class="k">${esc(k)}：</span>${esc(v)}</p>`;
    const c = r.company_info || {};
    const m = r.match || {};
    const s = r.salary || {};
    const cm = r.commute || {};

    const card = document.createElement("div");
    card.className = "report-card";
    card.innerHTML = `
      <div class="banner ${conclusionClass}">
        <h2>${esc(r.conclusion)} · 综合评分 ${esc(r.overall_score)}</h2>
        <p>${esc(r.summary)}</p>
      </div>
      <div class="cards">
        <div class="card">
          <h3>公司背景</h3>
          ${kv("简介", c.profile)}
          ${kv("规模/融资", c.scale)}
          ${kv("业务与口碑", c.reputation)}
        </div>
        <div class="card">
          <h3>岗位匹配度 (${esc(m.match_score ?? "—")} 分)</h3>
          <p><strong>匹配点</strong></p>${list(m.matched_points)}
          <p><strong>差距点</strong></p>${list(m.gap_points)}
          <p><strong>面试准备</strong></p>${list(m.prep_suggestions)}
        </div>
        <div class="card">
          <h3>薪资分析</h3>
          ${kv("市场范围", s.market_range)}
          ${kv("与期望对比", s.vs_expectation)}
          ${kv("性价比", s.assessment)}
        </div>
        <div class="card">
          <h3>通勤分析</h3>
          ${kv("路线", cm.route)}
          ${kv("时长", cm.duration)}
          ${kv("评估", cm.assessment)}
        </div>
      </div>
    `;
    contentEl.appendChild(card);
    scrollBottom();
  }

  function handleEvent(evt) {
    switch (evt.type) {
      case "message":
        appendBubble(evt.content);
        break;
      case "ask":
        appendBubble(evt.content, "ask");
        break;
      case "step":
        addStep(evt.name, evt.thought);
        break;
      case "thought":
        addStep("自主推理", evt.content);
        break;
      case "tool":
        addTool(evt.name, evt.args);
        break;
      case "tool_result":
        addResult(evt.summary);
        break;
      case "report":
        renderReportCard(evt.data);
        lastReport = evt.data;
        chatHistory.push({ role: "assistant", content: "已生成岗位可行性报告：" + (evt.data.summary || "") });
        break;
      case "chat_start":
        startChatBubble();
        break;
      case "chat_delta":
        appendChatDelta(evt.content);
        break;
      case "chat_end":
        endChatBubble(evt.content);
        break;
      case "error":
        appendBubble("出错了：" + evt.content, "ask");
        break;
    }
  }

  try {
    const res = await fetch("/api/agent/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        context: collectContext(),
        history: chatHistory.slice(0, -1),
        last_report: lastReport,
      }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || "请求失败");
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n\n")) !== -1) {
        const chunk = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        const dataLine = chunk.split("\n").find((l) => l.startsWith("data:"));
        if (dataLine) {
          try {
            handleEvent(JSON.parse(dataLine.slice(5).trim()));
          } catch (e) {
            /* 忽略解析失败的单条事件 */
          }
        }
      }
    }
  } catch (err) {
    appendBubble("出错了：" + err.message, "ask");
  } finally {
    sendBtn.disabled = false;
    chatInput.focus();
  }
}

sendBtn.addEventListener("click", sendMessage);
chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});
