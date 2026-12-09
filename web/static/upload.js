const form = document.querySelector("#upload-form");
const fields = form.querySelector("fieldset");
let credential = document.querySelector("#credential");
const fileInput = document.querySelector("#file");
const fileLabel = document.querySelector("#file-label");
const feedback = document.querySelector("#feedback");
let apiBaseUrl;
let maxFileMib;

async function loadUploadSettings() {
  try {
    const configResponse = await fetch("config.json", { cache: "no-store" });
    if (!configResponse.ok) throw new Error("Could not load frontend configuration");
    const config = await configResponse.json();
    apiBaseUrl = config.apiBaseUrl.replace(/\/+$/, "");

    const settingsResponse = await fetch(`${apiBaseUrl}/upload-settings`);
    if (!settingsResponse.ok) throw new Error("Could not load upload settings");
    const settings = await settingsResponse.json();
    maxFileMib = settings.max_file_mib;
    document.querySelector("#file-hint").textContent = `每次一个文件，最大 ${maxFileMib} MB`;

    const demoUsers = Object.entries(settings.demo_users);
    if (demoUsers.length) {
      const selector = document.createElement("select");
      selector.id = credential.id;
      selector.required = true;
      for (const [user, token] of demoUsers) selector.add(new Option(user, token));
      document.querySelector('label[for="credential"]').textContent = "本地测试用户";
      credential.replaceWith(selector);
      credential = selector;
    }
    fields.disabled = false;
  } catch {
    feedback.dataset.state = "error";
    feedback.textContent = "无法连接上传服务。请检查 API 地址和服务状态，然后刷新页面。";
  }
}

fileInput.addEventListener("change", () => {
  fileLabel.textContent = fileInput.files[0]?.name ?? "选择 PDF 文件";
  feedback.replaceChildren();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (fields.disabled) return;
  if (fileInput.files[0].size > maxFileMib * 1024 * 1024) {
    feedback.dataset.state = "error";
    feedback.textContent = `文件大小不能超过 ${maxFileMib} MB。`;
    return;
  }

  const formData = new FormData(form);
  fields.disabled = true;
  feedback.dataset.state = "uploading";
  feedback.textContent = "正在上传…";

  try {
    const response = await fetch(`${apiBaseUrl}/documents`, {
      method: "POST",
      headers: { Authorization: `Bearer ${credential.value.trim()}` },
      body: formData,
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      feedback.dataset.state = "error";
      feedback.textContent = result.error ?? (response.status === 413
        ? `文件大小不能超过 ${maxFileMib} MB。`
        : "上传失败，请稍后重试。");
      return;
    }

    feedback.dataset.state = "success";
    feedback.textContent = `${result.filename} 已上传到 ${result.user_id} 的资料目录。`;
    const details = document.createElement("small");
    details.textContent = `待导入 · 文档 ID ${result.document_id}`;
    feedback.append(details);
    fileInput.value = "";
    fileLabel.textContent = "选择 PDF 文件";
  } catch {
    feedback.dataset.state = "error";
    feedback.textContent = "上传请求中断，请检查连接后重试。";
  } finally {
    fields.disabled = false;
  }
});

loadUploadSettings();
