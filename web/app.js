const form = document.getElementById("track-form");
const cutToggle = document.getElementById("is-cut");
const logTrack = document.getElementById("log-track");
const resultList = document.getElementById("result-list");
const depsWarn = document.getElementById("deps-warn");
const statusDot = document.getElementById("status-dot");
const actionStrip = document.getElementById("action-strip");
const primaryAction = document.getElementById("primary-action");
const actionLabel = document.getElementById("action-label");
const actionReset = document.getElementById("action-reset");
const successPanel = document.getElementById("success-panel");
const successTitle = document.getElementById("success-title");
const workspace = document.querySelector(".workspace");
const celebrateCanvas = document.getElementById("celebrate");
const copyStkBtn = document.getElementById("copy-stk");
const copyStkHint = document.getElementById("copy-stk-hint");
const DONATE_STK = "879779792";

const toolPanel = form?.closest(".workspace__body");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const API_BASE = (window.LINK2FILE_API || "").replace(/\/$/, "");

function apiUrl(path) {
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE}${p}`;
}

function showCloudHint() {
  if (!API_BASE) return;
  const intro = document.querySelector(".workspace__intro");
  if (!intro || document.getElementById("cloud-hint")) return;
  const p = document.createElement("p");
  p.id = "cloud-hint";
  p.className = "workspace__cloud-hint muted";
  p.textContent =
    "API cloud: job bất đồng bộ — chờ xong rồi tải. Giới hạn ~20 phút/clip; clip ngắn ổn định hơn.";
  intro.appendChild(p);
}

showCloudHint();

function resolveDownloadUrl(url) {
  if (!url || /^https?:\/\//i.test(url)) return url;
  return apiUrl(url);
}

/** @type {{ url?: string; filename?: string } | null} */
let downloadMeta = null;

const ACTION_LABELS = {
  idle: "Chuyển đổi",
  converting: "Đang chuyển đổi…",
  download: "Tải xuống",
};

function setActionPhase(phase) {
  if (!actionStrip || !actionLabel || !primaryAction) return;
  actionStrip.dataset.phase = phase;
  actionLabel.textContent = ACTION_LABELS[phase] || ACTION_LABELS.idle;

  const isConverting = phase === "converting";
  const isDownload = phase === "download";

  form?.setAttribute("aria-busy", isConverting ? "true" : "false");
  primaryAction.disabled = isConverting;
  primaryAction.type = isDownload ? "button" : "submit";

  if (actionReset) actionReset.hidden = !isDownload;
}

function setCutFieldsVisible(on) {
  form?.classList.toggle("is-cutting", on);
  toolPanel?.classList.toggle("is-cutting", on);
  const cutBlock = document.getElementById("cut-fields");
  if (cutBlock) cutBlock.setAttribute("aria-hidden", on ? "false" : "true");
  form?.querySelectorAll(".cut-fields input").forEach((el) => {
    el.disabled = !on;
    if (!on) el.value = "";
  });
}

cutToggle?.addEventListener("change", () => setCutFieldsVisible(cutToggle.checked));
setCutFieldsVisible(cutToggle?.checked ?? false);
setActionPhase("idle");

function appendLog(line) {
  const div = document.createElement("div");
  div.className = "ui-term__ln ui-term__log";
  div.textContent = line;
  logTrack.appendChild(div);
  const screen = div.closest(".ui-term__screen");
  if (screen) screen.scrollTop = screen.scrollHeight;
}

function resetLog() {
  logTrack.innerHTML =
    '<div class="ui-term__ln ui-term__cmd"><span class="ui-term__cwd">~</span><span class="ui-term__sig">$</span><span class="ui-term__typed">Sẵn sàng</span></div>';
}

function clearError() {
  resultList.innerHTML = "";
}

function resetFlow() {
  downloadMeta = null;
  workspace?.classList.remove("workspace--done");
  successPanel?.setAttribute("hidden", "");
  workspace?.classList.remove("is-celebrating");
  setActionPhase("idle");
  const status = form?.querySelector("[data-form-status]");
  if (status) status.hidden = true;
}

function selectedFormat() {
  const hidden = form?.querySelector('input[name="output_format"]');
  return hidden?.value || "mp3";
}

function showSuccess(data) {
  const ext = data.format || "mp3";
  downloadMeta = {
    url: resolveDownloadUrl(data.download_url),
    filename: `${data.title}.${ext}`,
  };
  if (successTitle) successTitle.textContent = downloadMeta.filename;
  successPanel?.removeAttribute("hidden");
  workspace?.classList.add("workspace--done");
  setActionPhase("download");
  document.getElementById("tool")?.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "nearest" });
  runCelebrate();
}

function triggerFileDownload() {
  if (!downloadMeta?.url) return;
  const a = document.createElement("a");
  a.href = downloadMeta.url;
  a.download = downloadMeta.filename || "media.mp3";
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

primaryAction?.addEventListener("click", (e) => {
  if (actionStrip?.dataset.phase === "download") {
    e.preventDefault();
    triggerFileDownload();
  }
});

actionReset?.addEventListener("click", () => resetFlow());

function renderError(title, message) {
  const row = document.createElement("p");
  row.className = "result-row";
  row.innerHTML = `<b>${escapeHtml(title)}</b> — <span class="muted">${escapeHtml(message)}</span>`;
  resultList.appendChild(row);
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function runCelebrate() {
  if (reducedMotion || !celebrateCanvas || !workspace) return;
  const ctx = celebrateCanvas.getContext("2d");
  if (!ctx) return;

  const rect = celebrateCanvas.parentElement?.getBoundingClientRect();
  const w = (celebrateCanvas.width = Math.floor(rect?.width || 520));
  const h = (celebrateCanvas.height = Math.floor(rect?.height || 320));
  workspace.classList.add("is-celebrating");

  const colors = ["#0f7d45", "#2b2622", "#a29c99", "#c4a574", "#5a8f6e"];
  const particles = Array.from({ length: 36 }, () => ({
    x: w * 0.5 + (Math.random() - 0.5) * 40,
    y: h * 0.35,
    vx: (Math.random() - 0.5) * 5,
    vy: Math.random() * -6 - 2,
    life: 1,
    decay: 0.012 + Math.random() * 0.01,
    r: 2 + Math.random() * 3,
    color: colors[Math.floor(Math.random() * colors.length)],
  }));

  let frame = 0;
  const maxFrames = 72;

  function tick() {
    ctx.clearRect(0, 0, w, h);
    let alive = 0;
    for (const p of particles) {
      if (p.life <= 0) continue;
      alive++;
      p.x += p.vx;
      p.y += p.vy;
      p.vy += 0.12;
      p.life -= p.decay;
      ctx.globalAlpha = Math.max(0, p.life) * 0.85;
      ctx.fillStyle = p.color;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    frame++;
    if (frame < maxFrames && alive > 0) {
      requestAnimationFrame(tick);
    } else {
      ctx.clearRect(0, 0, w, h);
      workspace.classList.remove("is-celebrating");
    }
  }
  requestAnimationFrame(tick);
}

copyStkBtn?.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(DONATE_STK);
    if (copyStkHint) {
      copyStkHint.hidden = false;
      setTimeout(() => {
        copyStkHint.hidden = true;
      }, 2500);
    }
  } catch {
    window.prompt("Sao chép số tài khoản:", DONATE_STK);
  }
});

function formToItem(fd) {
  return {
    title: fd.get("title")?.toString().trim() || "",
    link_youtube: fd.get("link_youtube")?.toString().trim() || "",
    output_format: fd.get("output_format")?.toString() || "mp3",
    is_cut: fd.get("is_cut") === "on",
    start_second: fd.get("start_second")?.toString().trim() || "",
    end_second: fd.get("end_second")?.toString().trim() || "",
  };
}

const POLL_MS = 2500;
const POLL_MAX_MS = 45 * 60 * 1000;

function userFacingError(data, status) {
  if (status === 429 || data?.code === "rate_limit") {
    return data?.error || "Quá nhiều lượt trong giờ qua. Thử lại sau.";
  }
  if (status === 410 || data?.code === "use_jobs") {
    return "Máy chủ chỉ hỗ trợ job — vui lòng tải lại trang.";
  }
  if (status === 503) {
    return "Máy chủ đang khởi động lại. Thử lại sau vài giây.";
  }
  return data?.error || "Có lỗi khi chuyển đổi.";
}

async function createJob(body) {
  const res = await fetch(apiUrl("/api/jobs"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(userFacingError(data, res.status));
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

async function fetchJob(jobId) {
  const res = await fetch(apiUrl(`/api/jobs/${jobId}`));
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(userFacingError(data, res.status));
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function runJobUntilDone(body, onProgress) {
  const created = await createJob(body);
  const jobId = created.jobId;
  if (!jobId) {
    throw new Error("Máy chủ không trả jobId.");
  }
  const started = Date.now();
  onProgress?.("queued");
  while (Date.now() - started < POLL_MAX_MS) {
    const snap = await fetchJob(jobId);
    if (snap.status === "done" && snap.download_url) {
      return {
        ok: true,
        title: snap.title,
        format: snap.format || "mp3",
        download_url: snap.download_url,
      };
    }
    if (snap.status === "failed") {
      return { ok: false, error: snap.error || "Chuyển đổi thất bại." };
    }
    onProgress?.(snap.status || "running");
    await sleep(POLL_MS);
  }
  return {
    ok: false,
    error: "Hết thời gian chờ (video quá dài hoặc máy chủ bận). Thử clip ngắn hơn.",
    code: "poll_timeout",
  };
}

async function postDownloadSync(body) {
  const res = await fetch(apiUrl("/api/download"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return { status: res.status, data: await res.json() };
}

async function convertItem(item, onProgress) {
  try {
    return await runJobUntilDone(item, onProgress);
  } catch (err) {
    if (err.status === 404 && !API_BASE) {
      const { status, data } = await postDownloadSync(item);
      if (!data?.ok && status >= 400) {
        return { ok: false, error: userFacingError(data, status) };
      }
      return data;
    }
    throw err;
  }
}

function setHealthDot(ok) {
  if (!statusDot) return;
  statusDot.classList.toggle("status-dot--ok", ok);
  statusDot.classList.toggle("status-dot--bad", !ok);
  statusDot.title = ok ? "Sẵn sàng (yt-dlp, ffmpeg)" : "Thiếu phụ thuộc";
}

form?.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (actionStrip?.dataset.phase === "download") return;

  resetFlow();
  clearError();
  resetLog();
  const item = formToItem(new FormData(form));
  appendLog(`> Chuyển đổi "${item.title}"…`);
  const status = form.querySelector("[data-form-status]");
  status.hidden = true;
  setActionPhase("converting");
  try {
    const data = await convertItem(item, (phase) => {
      if (phase === "running") appendLog("… đang xử lý trên máy chủ");
    });
    if (data.ok) {
      appendLog(`✓ Xong: ${data.title}`);
      showSuccess(data);
    } else {
      const msg = data.error || "Thất bại";
      appendLog(`✗ ${msg}`);
      status.textContent = msg;
      status.hidden = false;
      setActionPhase("idle");
      renderError(item.title, msg);
      document.querySelector(".log-details")?.setAttribute("open", "");
    }
  } catch (err) {
    const msg =
      err.message ||
      (API_BASE
        ? "Không kết nối được API cloud. Kiểm tra mạng hoặc thử lại sau."
        : "Không gọi được máy chủ. Chạy python3 web/server.py.");
    appendLog(`✗ ${msg}`);
    status.textContent = msg;
    status.hidden = false;
    setActionPhase("idle");
    renderError(item.title, msg);
  }
});

fetch(apiUrl("/api/health"))
  .then((r) => r.json())
  .then((data) => {
    const ok = Boolean(data.deps?.yt_dlp && data.deps?.ffmpeg);
    setHealthDot(ok);
    if (API_BASE && data.cors_origin_ok === false) {
      depsWarn.hidden = false;
      depsWarn.textContent =
        "CORS chưa khớp: Railway ALLOWED_ORIGINS phải trùng URL trang này (https, không slash cuối).";
    }
    if (!ok) {
      depsWarn.hidden = false;
      depsWarn.textContent =
        "Thiếu yt-dlp hoặc ffmpeg. Cài: brew install yt-dlp ffmpeg rồi khởi động lại server.";
    }
  })
  .catch(() => {
    setHealthDot(false);
    depsWarn.hidden = false;
    depsWarn.textContent = API_BASE
      ? "Không gọi được API cloud (thường do CORS). Trên Railway đặt ALLOWED_ORIGINS đúng URL Vercel, ví dụ https://utube-to-music.vercel.app"
      : "Chạy server: python3 web/server.py từ thư mục dự án.";
  });