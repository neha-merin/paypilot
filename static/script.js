/* PayPilot Dynamic Frontend Controller (Member 5) */
/* Tokens live only in sessionStorage; zero secrets or API keys are stored in code. */

const SESSION_KEYS = {
  token: "paypilot_token",
  role: "paypilot_role",
  userId: "paypilot_user_id",
  name: "paypilot_name",
  email: "paypilot_email",
};

const HTTP_STATUS_DESCRIPTIONS = {
  400: "The submitted payload failed validation. Check required fields and formats.",
  401: "Authentication failed or your session token is missing/expired.",
  403: "Your account role does not have permission for this resource.",
  404: "The requested API endpoint or record could not be found.",
  405: "HTTP method is not allowed on this endpoint.",
  409: "The action conflicts with the current ticket or account state.",
  500: "The backend encountered an unexpected processing error.",
};

function escapeHtml(value) {
  if (value === null || value === undefined) {
    return "";
  }
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getToken() {
  return sessionStorage.getItem(SESSION_KEYS.token);
}

function saveSession(authData) {
  if (authData.access_token) {
    sessionStorage.setItem(SESSION_KEYS.token, authData.access_token);
  }
  if (authData.role) {
    sessionStorage.setItem(SESSION_KEYS.role, authData.role);
  }
  if (authData.user_id !== undefined && authData.user_id !== null) {
    sessionStorage.setItem(SESSION_KEYS.userId, String(authData.user_id));
  }
  if (authData.name) {
    sessionStorage.setItem(SESSION_KEYS.name, authData.name);
  }
  if (authData.email) {
    sessionStorage.setItem(SESSION_KEYS.email, authData.email);
  }
}

function clearSession() {
  Object.values(SESSION_KEYS).forEach((key) => sessionStorage.removeItem(key));
}

function logoutUser() {
  clearSession();
  window.location.href = "/login";
}

function startUtcClock() {
  const clockEl = document.getElementById("utcClock");
  if (!clockEl) return;
  const tick = () => {
    const iso = new Date().toISOString().slice(0, 19).replace("T", " ");
    clockEl.textContent = `${iso} UTC`;
  };
  tick();
  setInterval(tick, 1000);
}

function showAlert(elementId, details, type = "error") {
  const el = document.getElementById(elementId);
  if (!el) return;

  let code = "";
  let title = "";
  let description = "";

  if (typeof details === "string") {
    code = type === "success" ? "OK" : type === "warning" ? "WARN" : "INFO";
    title = type === "success" ? "Success" : type === "warning" ? "Attention" : "Notice";
    description = details;
  } else if (details && typeof details === "object") {
    code = details.code || (details.status ? `HTTP ${details.status}` : "ERROR");
    title = details.title || details.error || "Request Failed";
    description =
      details.description ||
      details.message ||
      HTTP_STATUS_DESCRIPTIONS[details.status] ||
      "Please check your input or try again.";
  }

  el.className = `alert alert-${type}`;
  el.innerHTML = `
    <span class="alert-code">${escapeHtml(code)}</span>
    <div class="alert-body">
      <div class="alert-title">${escapeHtml(title)}</div>
      <div class="alert-desc">${escapeHtml(description)}</div>
    </div>
  `;
  el.classList.remove("hidden");
}

function hideAlert(elementId) {
  const el = document.getElementById(elementId);
  if (!el) return;
  el.classList.add("hidden");
  el.innerHTML = "";
}

async function apiRequest(url, options = {}) {
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch (networkErr) {
    const err = new Error("Unable to reach PayPilot backend server.");
    err.status = 0;
    err.code = "NETWORK_ERROR";
    err.title = "Connection Error";
    err.description =
      networkErr?.message ||
      "Cannot connect to the Flask server. Ensure app.py is running.";
    throw err;
  }

  let payload = {};
  try {
    payload = await response.json();
  } catch {
    payload = {};
  }

  if (response.status === 401) {
    const onAuthPage =
      window.location.pathname === "/login" ||
      window.location.pathname === "/register" ||
      window.location.pathname === "/";
    if (!onAuthPage) {
      clearSession();
      window.location.href = "/login";
    }
  }

  if (!response.ok) {
    const title = payload.error || response.statusText || `Request Error`;
    const description =
      payload.message ||
      HTTP_STATUS_DESCRIPTIONS[response.status] ||
      `Server returned status ${response.status}.`;
    const err = new Error(`${title}: ${description}`);
    err.status = response.status;
    err.code = `HTTP ${response.status}`;
    err.title = title;
    err.description = description;
    err.payload = payload;
    throw err;
  }

  return payload;
}

async function ensureAuthenticated(options = { adminOnly: false }) {
  const token = getToken();
  if (!token) {
    window.location.href = "/login";
    return null;
  }

  try {
    const profile = await apiRequest("/api/profile", { method: "GET" });
    saveSession(profile);
    updateNavbar(profile);
    if (options.adminOnly && profile.role !== "admin") {
      window.location.href = "/submit";
      return null;
    }
    return profile;
  } catch {
    clearSession();
    window.location.href = "/login";
    return null;
  }
}

function updateNavbar(profile) {
  const nameEl = document.getElementById("navUserName");
  const roleEl = document.getElementById("navUserRole");
  const dashboardLink = document.getElementById("navDashboard");
  const escalationsLink = document.getElementById("navEscalations");
  const logoutBtn = document.getElementById("logoutBtn");

  if (nameEl) {
    nameEl.textContent = profile.name || profile.email || "User";
  }
  if (roleEl) {
    roleEl.textContent = (profile.role || "agent").toUpperCase();
    roleEl.className = `badge ${
      profile.role === "admin" ? "badge-p4" : "badge-not_required"
    }`;
  }
  if (dashboardLink) {
    dashboardLink.classList.toggle("hidden", profile.role !== "admin");
  }
  if (escalationsLink) {
    escalationsLink.classList.toggle("hidden", profile.role !== "admin");
  }
  if (logoutBtn && !logoutBtn.dataset.bound) {
    logoutBtn.dataset.bound = "true";
    logoutBtn.addEventListener("click", logoutUser);
  }
}

function bindPasswordToggles() {
  document.querySelectorAll("[data-toggle-pw]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.dataset.togglePw);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.textContent = show ? "Hide" : "Show";
    });
  });
}

function renderStatusBadge(status) {
  const safe = escapeHtml(status || "unknown");
  const label = safe.replace(/_/g, " ");
  return `<span class="badge badge-${safe}">${label}</span>`;
}

function renderPriorityBadge(priority) {
  const safe = escapeHtml(priority || "P4");
  return `<span class="badge badge-${safe.toLowerCase()}">${safe}</span>`;
}

function renderApprovalBadge(approvalStatus) {
  const safe = escapeHtml(approvalStatus || "not_required");
  const label = safe.replace(/_/g, " ");
  return `<span class="badge badge-${safe}">${label}</span>`;
}

function formatDurationMinutes(totalMinutes) {
  const absMins = Math.abs(Math.round(totalMinutes));
  const hours = Math.floor(absMins / 60);
  const mins = absMins % 60;
  return hours > 0 ? `${hours}h ${mins}m` : `${mins}m`;
}

function computeSlaIndicator(ticket) {
  const deadlineMs = Date.parse(ticket.sla_deadline || "");
  if (Number.isNaN(deadlineMs)) {
    return { text: "No SLA", cssClass: "sla-ok" };
  }

  if (ticket.status === "resolved") {
    const resolvedMs = Date.parse(ticket.resolved_at || "");
    if (!Number.isNaN(resolvedMs) && resolvedMs > deadlineMs) {
      const diffMins = (resolvedMs - deadlineMs) / 60000;
      return {
        text: `Breached (+${formatDurationMinutes(diffMins)})`,
        cssClass: "sla-breached",
      };
    }
    return { text: "Met SLA", cssClass: "sla-ok" };
  }

  const remainingMins = (deadlineMs - Date.now()) / 60000;
  if (remainingMins < 0) {
    return {
      text: `Breached (${formatDurationMinutes(remainingMins)} ago)`,
      cssClass: "sla-breached",
    };
  }
  if (remainingMins <= 60) {
    return {
      text: `${formatDurationMinutes(remainingMins)} left`,
      cssClass: "sla-soon",
    };
  }
  return {
    text: `${formatDurationMinutes(remainingMins)} left`,
    cssClass: "sla-ok",
  };
}

function renderSlaPill(ticket) {
  const info = computeSlaIndicator(ticket);
  return `<span class="sla-pill ${info.cssClass}">${escapeHtml(info.text)}</span>`;
}

function formatUtcDisplay(isoString) {
  if (!isoString) return "—";
  return escapeHtml(isoString.replace("T", " ").replace("Z", " UTC"));
}

function animateMetricNumber(elementId, targetValue, suffix = "") {
  const el = document.getElementById(elementId);
  if (!el) return;
  const numeric = Number(targetValue);
  if (!Number.isFinite(numeric)) {
    el.textContent = `${targetValue}${suffix}`;
    return;
  }
  const isFloat = !Number.isInteger(numeric);
  const start = 0;
  const duration = 350;
  const startTime = performance.now();

  const frame = (now) => {
    const progress = Math.min((now - startTime) / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    const val = start + (numeric - start) * eased;
    el.textContent = `${isFloat ? val.toFixed(1) : Math.round(val)}${suffix}`;
    if (progress < 1) {
      requestAnimationFrame(frame);
    } else {
      el.textContent = `${numeric}${suffix}`;
    }
  };
  requestAnimationFrame(frame);
}

function renderGaugeRing(containerId, percentage, label, color) {
  const container = document.getElementById(containerId);
  if (!container) return;
  const clamped = Math.max(0, Math.min(100, Math.round(percentage)));
  const radius = 48;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clamped / 100) * circumference;

  container.innerHTML = `
    <div class="ring-box">
      <svg class="ring-svg" viewBox="0 0 120 120">
        <circle class="ring-bg" cx="60" cy="60" r="${radius}"></circle>
        <circle
          class="ring-progress"
          cx="60"
          cy="60"
          r="${radius}"
          stroke="${escapeHtml(color)}"
          stroke-dasharray="${circumference.toFixed(2)}"
          stroke-dashoffset="${offset.toFixed(2)}"
        ></circle>
      </svg>
      <div class="ring-center">
        <span class="ring-pct">${clamped}%</span>
        <span class="ring-sub">${escapeHtml(label)}</span>
      </div>
    </div>
  `;
}

function setupHiDpiCanvas(canvasId) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return null;
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(rect.width || 320, 260);
  const height = Math.max(rect.height || 240, 200);
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  return { ctx, width, height };
}

function drawEmptyCanvasState(ctx, width, height, label) {
  ctx.fillStyle = "rgba(148, 163, 184, 0.7)";
  ctx.font = "600 13px Inter, Segoe UI, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(label, width / 2, height / 2);
}

function renderTrendChart(tickets) {
  const setup = setupHiDpiCanvas("trendChartCanvas");
  if (!setup) return;
  const { ctx, width, height } = setup;

  if (!tickets.length) {
    drawEmptyCanvasState(ctx, width, height, "No ticket timeline data yet");
    return;
  }

  const buckets = new Map();
  tickets.forEach((t) => {
    const key = (t.created_at || "").slice(0, 13);
    if (!key) return;
    if (!buckets.has(key)) buckets.set(key, { created: 0, resolved: 0 });
    buckets.get(key).created += 1;
    if (t.status === "resolved") {
      buckets.get(key).resolved += 1;
    }
  });

  const sortedKeys = Array.from(buckets.keys()).sort().slice(-8);
  if (!sortedKeys.length) {
    drawEmptyCanvasState(ctx, width, height, "No valid UTC timestamps");
    return;
  }

  const createdVals = sortedKeys.map((k) => buckets.get(k).created);
  const resolvedVals = sortedKeys.map((k) => buckets.get(k).resolved);
  const maxVal = Math.max(...createdVals, ...resolvedVals, 2);

  const pad = { top: 20, right: 16, bottom: 32, left: 32 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
  ctx.lineWidth = 1;
  ctx.fillStyle = "rgba(148, 163, 184, 0.7)";
  ctx.font = "500 11px Inter, Segoe UI, sans-serif";
  ctx.textAlign = "right";

  for (let i = 0; i <= 4; i += 1) {
    const y = pad.top + (plotH * i) / 4;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
    const tick = Math.round(maxVal * (1 - i / 4));
    ctx.fillText(String(tick), pad.left - 6, y + 4);
  }

  const xAt = (idx) =>
    sortedKeys.length === 1
      ? pad.left + plotW / 2
      : pad.left + (plotW * idx) / (sortedKeys.length - 1);
  const yAt = (val) => pad.top + plotH - (val / maxVal) * plotH;

  const drawSeries = (vals, strokeColor, fillTop, fillBottom) => {
    const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
    grad.addColorStop(0, fillTop);
    grad.addColorStop(1, fillBottom);

    ctx.beginPath();
    vals.forEach((v, i) => {
      const x = xAt(i);
      const y = yAt(v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.lineTo(xAt(vals.length - 1), pad.top + plotH);
    ctx.lineTo(xAt(0), pad.top + plotH);
    ctx.closePath();
    ctx.fillStyle = grad;
    ctx.fill();

    ctx.beginPath();
    vals.forEach((v, i) => {
      const x = xAt(i);
      const y = yAt(v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = strokeColor;
    ctx.lineWidth = 2.4;
    ctx.stroke();

    vals.forEach((v, i) => {
      ctx.beginPath();
      ctx.arc(xAt(i), yAt(v), 3.6, 0, Math.PI * 2);
      ctx.fillStyle = strokeColor;
      ctx.fill();
    });
  };

  drawSeries(createdVals, "#38bdf8", "rgba(56,189,248,0.28)", "rgba(56,189,248,0)");
  drawSeries(resolvedVals, "#10b981", "rgba(16,185,129,0.24)", "rgba(16,185,129,0)");

  ctx.fillStyle = "rgba(148, 163, 184, 0.8)";
  ctx.textAlign = "center";
  sortedKeys.forEach((k, i) => {
    const label = `${k.slice(5, 10)} ${k.slice(11, 13)}h`;
    if (sortedKeys.length <= 5 || i % 2 === 0 || i === sortedKeys.length - 1) {
      ctx.fillText(label, xAt(i), height - 10);
    }
  });
}

function renderCategoryChart(tickets) {
  const setup = setupHiDpiCanvas("categoryChartCanvas");
  if (!setup) return;
  const { ctx, width, height } = setup;

  const categories = [
    "card_fraud",
    "chargeback",
    "ach_return",
    "billing_error",
    "settlement_issue",
    "gateway_failure",
    "payout_issue",
    "other",
  ];

  const stats = categories.map((cat) => {
    const matching = tickets.filter((t) => t.category === cat);
    const avgConf = matching.length
      ? matching.reduce((acc, t) => acc + (Number(t.confidence) || 0), 0) / matching.length
      : 0;
    return { cat, count: matching.length, avgConf };
  });

  if (!tickets.length) {
    drawEmptyCanvasState(ctx, width, height, "No category predictions yet");
    return;
  }

  const maxCount = Math.max(...stats.map((s) => s.count), 1);
  const pad = { top: 8, right: 44, bottom: 8, left: 108 };
  const plotW = width - pad.left - pad.right;
  const rowH = (height - pad.top - pad.bottom) / stats.length;

  ctx.font = "600 11px Inter, Segoe UI, sans-serif";
  stats.forEach((s, i) => {
    const y = pad.top + i * rowH;
    const barH = Math.min(12, rowH * 0.48);
    const barY = y + (rowH - barH) / 2;

    ctx.fillStyle = "rgba(203, 213, 225, 0.88)";
    ctx.textAlign = "right";
    ctx.fillText(s.cat.replace("_", " "), pad.left - 8, barY + barH - 2);

    ctx.fillStyle = "rgba(15, 23, 46, 0.9)";
    ctx.fillRect(pad.left, barY, plotW, barH);

    const w = (s.count / maxCount) * plotW;
    if (w > 0) {
      const grad = ctx.createLinearGradient(pad.left, 0, pad.left + w, 0);
      grad.addColorStop(0, "#6366f1");
      grad.addColorStop(1, "#38bdf8");
      ctx.fillStyle = grad;
      ctx.fillRect(pad.left, barY, w, barH);
    }

    ctx.fillStyle = s.count ? "#34d399" : "rgba(100,116,139,0.7)";
    ctx.textAlign = "left";
    const label = s.count ? `${s.count} · ${Math.round(s.avgConf * 100)}%` : "0";
    ctx.fillText(label, pad.left + plotW + 6, barY + barH - 2);
  });
}

function renderExposureChart(tickets) {
  const setup = setupHiDpiCanvas("exposureChartCanvas");
  if (!setup) return;
  const { ctx, width, height } = setup;

  const summaryEl = document.getElementById("exposureSummary");
  if (!tickets.length) {
    drawEmptyCanvasState(ctx, width, height, "No guardrail or exposure data");
    if (summaryEl) summaryEl.innerHTML = "";
    return;
  }

  const financialPending = tickets.filter(
    (t) => t.human_approval_required && t.approval_status === "pending"
  ).length;
  const otherEscalated = tickets.filter(
    (t) => t.status === "escalated" && !(t.human_approval_required && t.approval_status === "pending")
  ).length;
  const standard = Math.max(tickets.length - financialPending - otherEscalated, 0);

  const segments = [
    { label: "Standard Flow", count: standard, color: "#10b981" },
    { label: "Escalated Review", count: otherEscalated, color: "#f59e0b" },
    { label: "Financial Approval", count: financialPending, color: "#ef4444" },
  ];

  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) * 0.36;
  let angle = -Math.PI / 2;

  segments.forEach((seg) => {
    if (!seg.count) return;
    const slice = (seg.count / tickets.length) * Math.PI * 2;
    ctx.beginPath();
    ctx.arc(cx, cy, radius, angle, angle + slice);
    ctx.strokeStyle = seg.color;
    ctx.lineWidth = 22;
    ctx.stroke();
    angle += slice;
  });

  const totalsByCurrency = {};
  tickets.forEach((t) => {
    const cur = t.currency || "INR";
    totalsByCurrency[cur] = (totalsByCurrency[cur] || 0) + (Number(t.amount) || 0);
  });
  const topCurrency = Object.entries(totalsByCurrency).sort((a, b) => b[1] - a[1])[0];

  ctx.fillStyle = "#f8fafc";
  ctx.font = "800 18px Inter, Segoe UI, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(
    topCurrency ? `${topCurrency[1].toLocaleString()} ${topCurrency[0]}` : "0",
    cx,
    cy + 2
  );
  ctx.fillStyle = "rgba(148, 163, 184, 0.85)";
  ctx.font = "600 11px Inter, Segoe UI, sans-serif";
  ctx.fillText("Disputed Exposure", cx, cy + 20);

  if (summaryEl) {
    summaryEl.innerHTML = segments
      .map(
        (s) =>
          `<span class="legend-item"><span class="legend-dot" style="background:${s.color}"></span>${escapeHtml(
            s.label
          )}: ${s.count}</span>`
      )
      .join("");
  }
}

/* ---- Page Initializers ---- */

function initLoginPage() {
  bindPasswordToggles();
  const form = document.getElementById("loginForm");
  if (!form) return;

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Count-up animation for the hero statistics (skipped for reduced motion).
  if (!reduceMotion) {
    document.querySelectorAll("[data-count-to]").forEach((node) => {
      const target = Number(node.getAttribute("data-count-to")) || 0;
      const startedAt = performance.now();
      const duration = 900;
      const tick = (now) => {
        const progress = Math.min(1, (now - startedAt) / duration);
        node.textContent = String(Math.round(target * (1 - Math.pow(1 - progress, 3))));
        if (progress < 1) requestAnimationFrame(tick);
      };
      node.textContent = "0";
      requestAnimationFrame(tick);
    });
  }

  // Caps Lock warning on the password field.
  const passwordInput = document.getElementById("password");
  const capsHint = document.getElementById("capsHint");
  if (passwordInput && capsHint) {
    const syncCaps = (event) => {
      if (typeof event.getModifierState !== "function") return;
      capsHint.classList.toggle("hidden", !event.getModifierState("CapsLock"));
    };
    passwordInput.addEventListener("keydown", syncCaps);
    passwordInput.addEventListener("keyup", syncCaps);
    passwordInput.addEventListener("blur", () => capsHint.classList.add("hidden"));
  }

  const card = document.querySelector(".auth-card");
  const submitBtn = document.getElementById("loginSubmitBtn");
  const idleLabel = submitBtn ? submitBtn.textContent : "Sign In to Console";

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert("authAlert");
    submitBtn.disabled = true;
    submitBtn.classList.add("is-loading");
    submitBtn.innerHTML = '<span class="btn-spinner" aria-hidden="true"></span> Authenticating...';

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    let redirecting = false;

    try {
      const data = await apiRequest("/api/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      saveSession({ ...data, email });
      showAlert(
        "authAlert",
        {
          code: "HTTP 200",
          title: "Authenticated",
          description: `Signed in as ${data.role}. Redirecting...`,
        },
        "success"
      );
      redirecting = true;
      window.location.href = data.role === "admin" ? "/dashboard" : "/submit";
    } catch (err) {
      showAlert("authAlert", err, "error");
      if (card && !reduceMotion) {
        card.classList.remove("shake");
        void card.offsetWidth; // restart the animation
        card.classList.add("shake");
      }
    } finally {
      if (!redirecting) {
        submitBtn.disabled = false;
        submitBtn.classList.remove("is-loading");
        submitBtn.textContent = idleLabel;
      }
    }
  });
}

function initRegisterPage() {
  bindPasswordToggles();
  const form = document.getElementById("registerForm");
  const pwInput = document.getElementById("password");
  const pwFill = document.getElementById("pwMeterFill");
  const pwLabel = document.getElementById("pwMeterLabel");

  pwInput?.addEventListener("input", () => {
    const len = pwInput.value.length;
    if (!pwFill || !pwLabel) return;
    if (len === 0) {
      pwFill.style.width = "0%";
      pwLabel.textContent = "Minimum 8 characters";
    } else if (len < 8) {
      pwFill.style.width = `${Math.min((len / 8) * 50, 45)}%`;
      pwFill.style.background = "#ef4444";
      pwLabel.textContent = `${8 - len} more character(s) needed`;
    } else if (len < 12) {
      pwFill.style.width = "75%";
      pwFill.style.background = "#f59e0b";
      pwLabel.textContent = "Valid length";
    } else {
      pwFill.style.width = "100%";
      pwFill.style.background = "#10b981";
      pwLabel.textContent = "Strong length";
    }
  });

  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert("authAlert");
    const submitBtn = document.getElementById("registerSubmitBtn");

    const name = document.getElementById("name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    if (password.length < 8) {
      showAlert(
        "authAlert",
        {
          code: "HTTP 400",
          title: "Validation Error",
          description: "Password must be at least 8 characters long.",
        },
        "error"
      );
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Creating Account...";
    try {
      await apiRequest("/api/register", {
        method: "POST",
        body: JSON.stringify({ name, email, password }),
      });
      showAlert(
        "authAlert",
        {
          code: "HTTP 201",
          title: "Account Created",
          description: "Agent account registered. Redirecting to sign in...",
        },
        "success"
      );
      setTimeout(() => {
        window.location.href = "/login";
      }, 900);
    } catch (err) {
      showAlert("authAlert", err, "error");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Create Agent Account";
    }
  });
}

async function initDashboardPage() {
  const profile = await ensureAuthenticated({ adminOnly: true });
  if (!profile) return;

  let cachedTickets = [];
  let autoRefreshOn = true;

  async function refreshDashboard() {
    hideAlert("dashboardAlert");
    try {
      const [metrics, ticketResp] = await Promise.all([
        apiRequest("/api/dashboard", { method: "GET" }),
        apiRequest("/api/tickets", { method: "GET" }),
      ]);
      renderMetrics(metrics);
      cachedTickets = ticketResp.tickets || [];
      renderTrendChart(cachedTickets);
      renderCategoryChart(cachedTickets);
      renderExposureChart(cachedTickets);
      renderDashboardTickets();
    } catch (err) {
      showAlert("dashboardAlert", err, "error");
    }
  }

  function renderMetrics(m) {
    animateMetricNumber("metricTotal", m.total_tickets ?? 0);
    animateMetricNumber("metricResolved", m.resolved_tickets ?? 0);
    animateMetricNumber("metricPending", m.pending_tickets ?? 0);
    animateMetricNumber("metricInProgress", m.in_progress_tickets ?? 0);
    animateMetricNumber("metricEscalated", m.escalated_tickets ?? 0);
    animateMetricNumber("metricAvgHours", m.average_resolution_hours ?? 0, "h");
    animateMetricNumber("metricBreached", m.sla_breached_tickets ?? 0);

    const h12 = document.getElementById("metric12h");
    const h24 = document.getElementById("metric24h");
    if (h12) h12.textContent = m.resolved_last_12h ?? 0;
    if (h24) h24.textContent = m.resolved_last_24h ?? 0;

    const total = m.total_tickets || 0;
    const resolvedRate = total ? ((m.resolved_tickets || 0) / total) * 100 : 0;
    const slaHealthyCount = Math.max(total - (m.sla_breached_tickets || 0), 0);
    const slaHealthPct = total ? (slaHealthyCount / total) * 100 : 100;

    renderGaugeRing("slaHealthGauge", slaHealthPct, "SLA Health", "#10b981");
    renderGaugeRing("resolutionGauge", resolvedRate, "Resolved", "#6366f1");

    const slaMeta = document.getElementById("slaHealthMeta");
    if (slaMeta) {
      slaMeta.textContent = total
        ? `${slaHealthyCount} of ${total} tickets within SLA target`
        : "No tickets ingested yet";
    }

    const priorityCounts = m.priority_counts || { P1: 0, P2: 0, P3: 0, P4: 0 };
    const denom = Math.max(total, 1);
    const chartEl = document.getElementById("priorityChart");
    if (chartEl) {
      chartEl.innerHTML = ["P1", "P2", "P3", "P4"]
        .map((p) => {
          const count = priorityCounts[p] || 0;
          const pct = total ? Math.round((count / denom) * 100) : 0;
          return `
            <div class="chart-row clickable" data-filter-priority="${p}" title="Click to filter ${p} tickets">
              <div>${renderPriorityBadge(p)}</div>
              <div class="bar-track">
                <div class="bar-fill bar-${p.toLowerCase()}" style="width:${pct}%"></div>
              </div>
              <div class="muted" style="text-align:right">${count} (${pct}%)</div>
            </div>
          `;
        })
        .join("");

      chartEl.querySelectorAll("[data-filter-priority]").forEach((row) => {
        row.addEventListener("click", () => {
          const sel = document.getElementById("filterPriority");
          if (sel) {
            sel.value =
              sel.value === row.dataset.filterPriority ? "" : row.dataset.filterPriority;
            renderDashboardTickets();
          }
        });
      });
    }

    const statusChartEl = document.getElementById("statusChart");
    if (statusChartEl) {
      const statuses = [
        { key: "pending", label: "Pending", count: m.pending_tickets || 0, color: "#f59e0b" },
        { key: "in_progress", label: "In Progress", count: m.in_progress_tickets || 0, color: "#38bdf8" },
        { key: "escalated", label: "Escalated", count: m.escalated_tickets || 0, color: "#ef4444" },
        { key: "resolved", label: "Resolved", count: m.resolved_tickets || 0, color: "#10b981" },
      ];
      statusChartEl.innerHTML = statuses
        .map((s) => {
          const pct = total ? Math.round((s.count / denom) * 100) : 0;
          return `
            <div class="chart-row clickable" data-filter-status="${s.key}" title="Click to filter ${s.label} tickets">
              <div style="font-size:0.82rem;font-weight:600">${escapeHtml(s.label)}</div>
              <div class="bar-track">
                <div class="bar-fill" style="width:${pct}%;background:${s.color}"></div>
              </div>
              <div class="muted" style="text-align:right">${s.count} (${pct}%)</div>
            </div>
          `;
        })
        .join("");

      statusChartEl.querySelectorAll("[data-filter-status]").forEach((row) => {
        row.addEventListener("click", () => {
          const sel = document.getElementById("filterStatus");
          if (sel) {
            sel.value =
              sel.value === row.dataset.filterStatus ? "" : row.dataset.filterStatus;
            renderDashboardTickets();
          }
        });
      });
    }
  }

  function renderDashboardTickets() {
    const tbody = document.getElementById("ticketsTableBody");
    if (!tbody) return;
    const query = (document.getElementById("searchTickets")?.value || "").trim().toLowerCase();
    const statusFilter = document.getElementById("filterStatus")?.value || "";
    const priorityFilter = document.getElementById("filterPriority")?.value || "";

    const filtered = cachedTickets.filter((t) => {
      if (statusFilter && t.status !== statusFilter) return false;
      if (priorityFilter && t.priority !== priorityFilter) return false;
      if (query) {
        const hay = `${t.ticket_id} ${t.description} ${t.category}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="muted">No matching tickets found.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((t) => {
        const shortId = escapeHtml((t.ticket_id || "").slice(0, 8));
        return `
          <tr>
            <td class="mono"><a href="/tickets/${encodeURIComponent(t.ticket_id)}">${shortId}...</a></td>
            <td>${escapeHtml(t.description)}</td>
            <td><span class="chip">${escapeHtml(t.category)} · ${Math.round(
          (t.confidence || 0) * 100
        )}%</span></td>
            <td>${renderPriorityBadge(t.priority)}</td>
            <td>${renderStatusBadge(t.status)}</td>
            <td>${renderSlaPill(t)}</td>
            <td><a class="btn btn-secondary btn-sm" href="/tickets/${encodeURIComponent(t.ticket_id)}">Inspect</a></td>
          </tr>
        `;
      })
      .join("");
  }

  document.getElementById("searchTickets")?.addEventListener("input", renderDashboardTickets);
  document.getElementById("filterStatus")?.addEventListener("change", renderDashboardTickets);
  document.getElementById("filterPriority")?.addEventListener("change", renderDashboardTickets);
  document.getElementById("refreshDashboardBtn")?.addEventListener("click", refreshDashboard);

  const autoBtn = document.getElementById("autoRefreshBtn");
  autoBtn?.addEventListener("click", () => {
    autoRefreshOn = !autoRefreshOn;
    autoBtn.textContent = autoRefreshOn ? "Auto-Refresh: 15s" : "Auto-Refresh: Paused";
  });

  await refreshDashboard();
  window.addEventListener("resize", () => {
    renderTrendChart(cachedTickets);
    renderCategoryChart(cachedTickets);
    renderExposureChart(cachedTickets);
  });
  setInterval(() => {
    if (autoRefreshOn) refreshDashboard();
    else renderDashboardTickets();
  }, 15000);
}

async function initSubmitPage() {
  const profile = await ensureAuthenticated({ adminOnly: false });
  if (!profile) return;

  const form = document.getElementById("ticketForm");
  const resultCard = document.getElementById("submissionResult");
  const pipelineSteps = document.querySelectorAll("#pipelineStepper .step-node");

  function setPipelineStage(stageIndex, state = "active") {
    pipelineSteps.forEach((node, idx) => {
      node.classList.remove("active", "done", "warn");
      if (idx < stageIndex) node.classList.add("done");
      else if (idx === stageIndex) node.classList.add(state);
    });
  }

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.dataset.preset;
      const desc = document.getElementById("description");
      const amount = document.getElementById("amount");
      const affected = document.getElementById("affected_users");
      const serviceDown = document.getElementById("service_down");
      if (preset === "fraud") {
        desc.value =
          "Unauthorized debit card transaction spotted by cardholder, did not make this purchase, please block the card.";
        amount.value = "5000";
        affected.value = "1";
        serviceDown.checked = false;
      } else if (preset === "outage") {
        desc.value =
          "Payment gateway down and checkout error affecting all customers unable to process payments.";
        amount.value = "0";
        affected.value = "250";
        serviceDown.checked = true;
      } else if (preset === "billing") {
        desc.value =
          "Customer charged twice for the same order, duplicate charge needs review and refund check.";
        amount.value = "1200";
        affected.value = "1";
        serviceDown.checked = false;
      }
    });
  });

  async function loadMyTickets() {
    const tbody = document.getElementById("myTicketsBody");
    if (!tbody) return;
    try {
      const data = await apiRequest("/api/tickets", { method: "GET" });
      const tickets = data.tickets || [];
      if (!tickets.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="muted">No tickets submitted yet.</td></tr>`;
        return;
      }
      tbody.innerHTML = tickets
        .map((t) => {
          const shortId = escapeHtml((t.ticket_id || "").slice(0, 8));
          return `
            <tr>
              <td class="mono"><a href="/tickets/${encodeURIComponent(t.ticket_id)}">${shortId}...</a></td>
              <td>${escapeHtml(t.description)}</td>
              <td>${renderPriorityBadge(t.priority)}</td>
              <td>${renderStatusBadge(t.status)}</td>
              <td>${renderSlaPill(t)}</td>
              <td><a class="btn btn-secondary btn-sm" href="/tickets/${encodeURIComponent(t.ticket_id)}">Inspect</a></td>
            </tr>
          `;
        })
        .join("");
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="muted">${escapeHtml(
        err.description || err.message
      )}</td></tr>`;
    }
  }

  function renderSubmissionResult(ticket) {
    if (!resultCard) return;
    resultCard.classList.remove("hidden");

    const abstained =
      Boolean(ticket.abstain) || ticket.resolution === "INSUFFICIENT_KNOWLEDGE";
    const resolutionHtml = abstained
      ? `<div class="alert alert-warning"><span class="alert-code">ABSTAIN</span><div class="alert-body"><div class="alert-title">INSUFFICIENT_KNOWLEDGE</div><div class="alert-desc">No retrieved SOP met the 0.25 relevance threshold or citations were missing. Escalated for human review.</div></div></div>`
      : `<div class="resolution-box">${escapeHtml(ticket.resolution)}</div>`;

    const citations = (ticket.citations || [])
      .map((c) => `<span class="chip">${escapeHtml(c)}</span>`)
      .join("");

    const escalationHtml = ticket.escalation_required
      ? `<div class="alert alert-error" style="margin-top:0.85rem"><span class="alert-code">ESCALATED</span><div class="alert-body"><div class="alert-title">Human Review Required</div><div class="alert-desc">${escapeHtml(
          ticket.escalation_reason || "Guardrail triggered"
        )}</div></div></div>`
      : "";

    resultCard.innerHTML = `
      <div class="card-header">
        <h3 class="card-title">AI Triage &amp; Grounded Draft</h3>
        <div class="chips">
          ${renderPriorityBadge(ticket.priority)}
          ${renderStatusBadge(ticket.status)}
          ${renderApprovalBadge(ticket.approval_status)}
        </div>
      </div>
      <div class="detail-grid" style="margin-bottom:0.95rem">
        <div class="detail-item">
          <div class="detail-label">ML Category</div>
          <div class="detail-val">${escapeHtml(ticket.category)} (${Math.round(
      (ticket.confidence || 0) * 100
    )}%)</div>
        </div>
        <div class="detail-item">
          <div class="detail-label">SLA Target (${escapeHtml(ticket.sla_hours)}h)</div>
          <div class="detail-val">${renderSlaPill(ticket)}</div>
        </div>
        <div class="detail-item">
          <div class="detail-label">RAG Relevance</div>
          <div class="detail-val">${Math.round((ticket.relevance_score || 0) * 100)}%</div>
        </div>
      </div>
      <div class="detail-label">Grounded Resolution Guidance</div>
      ${resolutionHtml}
      ${citations ? `<div class="chips" style="margin-top:0.75rem">${citations}</div>` : ""}
      ${escalationHtml}
      <div style="margin-top:1rem">
        <a class="btn btn-primary btn-sm" href="/tickets/${encodeURIComponent(
          ticket.ticket_id
        )}">Open Full Ticket Dossier</a>
      </div>
    `;
  }

  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert("submitAlert");
    const submitBtn = document.getElementById("submitTicketBtn");
    submitBtn.disabled = true;
    submitBtn.textContent = "Processing Pipeline...";

    let stage = 0;
    setPipelineStage(0, "active");
    const timer = setInterval(() => {
      if (stage < 4) {
        stage += 1;
        setPipelineStage(stage, "active");
      }
    }, 180);

    const payload = {
      description: document.getElementById("description").value.trim(),
      amount: Number(document.getElementById("amount").value || 0),
      currency: document.getElementById("currency").value,
      affected_users: Number(document.getElementById("affected_users").value || 1),
      service_down: Boolean(document.getElementById("service_down").checked),
    };

    try {
      const resp = await apiRequest("/api/tickets", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      clearInterval(timer);
      setPipelineStage(6, "done");
      showAlert(
        "submitAlert",
        {
          code: "HTTP 201",
          title: "Ticket Created & Triaged",
          description: `Saved ticket ${resp.ticket.ticket_id} with status ${resp.ticket.status}.`,
        },
        "success"
      );
      renderSubmissionResult(resp.ticket);
      form.reset();
      document.getElementById("affected_users").value = "1";
      document.getElementById("amount").value = "0";
      await loadMyTickets();
    } catch (err) {
      clearInterval(timer);
      setPipelineStage(stage, "warn");
      showAlert("submitAlert", err, "error");
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit & Run AI Pipeline";
    }
  });

  await loadMyTickets();
}

async function initTicketDetailsPage() {
  const profile = await ensureAuthenticated({ adminOnly: false });
  if (!profile) return;

  const container = document.getElementById("ticketDetailContainer");
  const ticketId = container?.dataset.ticketId;
  if (!ticketId) return;

  async function loadTicket() {
    hideAlert("detailAlert");
    try {
      const resp = await apiRequest(`/api/tickets/${encodeURIComponent(ticketId)}`, {
        method: "GET",
      });
      renderTicket(resp.ticket);
    } catch (err) {
      showAlert("detailAlert", err, "error");
    }
  }

  function renderTicket(t) {
    const abstained =
      Boolean(t.abstain) || t.resolution === "INSUFFICIENT_KNOWLEDGE";
    const citations = (t.citations || [])
      .map((c) => `<span class="chip">${escapeHtml(c)}</span>`)
      .join("");

    const isAdmin = profile.role === "admin";
    const awaitingApproval =
      Boolean(t.human_approval_required) && t.approval_status === "pending";

    const s1 = "done";
    const s2 = t.status === "escalated" ? "warn" : "done";
    const s3 =
      t.approval_status === "approved"
        ? "done"
        : t.approval_status === "rejected" || awaitingApproval
        ? "warn"
        : t.status === "in_progress" || t.status === "resolved"
        ? "done"
        : "active";
    const s4 = t.status === "resolved" ? "done" : "";

    const adminControlsHtml = isAdmin
      ? `
        <div class="card" style="margin-top:1.25rem">
          <div class="card-header">
            <h3 class="card-title">Administrator Controls</h3>
            <span class="muted" style="font-size:0.82rem">All decisions are audit-logged; approvals never auto-execute payments.</span>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label for="statusSelect">Update Workflow Status</label>
              <div style="display:flex;gap:0.55rem">
                <select id="statusSelect">
                  ${["pending", "in_progress", "escalated", "resolved"]
                    .map(
                      (s) =>
                        `<option value="${s}" ${t.status === s ? "selected" : ""}>${s}</option>`
                    )
                    .join("")}
                </select>
                <button id="updateStatusBtn" class="btn btn-primary" type="button">Save Status</button>
              </div>
            </div>
          </div>
          ${
            awaitingApproval
              ? `
            <div style="border-top:1px solid var(--border);padding-top:1rem;margin-top:0.5rem">
              <div class="form-group">
                <label for="approvalReason">Human Review Note</label>
                <input id="approvalReason" type="text" placeholder="Reviewed by authorized administrator" />
              </div>
              <div style="display:flex;gap:0.65rem;flex-wrap:wrap">
                <button id="approveBtn" class="btn btn-success" type="button">Approve Financial Action</button>
                <button id="rejectBtn" class="btn btn-danger" type="button">Reject Financial Action</button>
              </div>
            </div>
          `
              : ""
          }
        </div>
      `
      : "";

    container.innerHTML = `
      <div class="stepper stepper-4">
        <div class="step-node ${s1}"><strong>1. Intake &amp; ML</strong>Sanitized &amp; classified</div>
        <div class="step-node ${s2}"><strong>2. Triage &amp; Guardrails</strong>${escapeHtml(
      t.priority
    )} · ${escapeHtml(t.status)}</div>
        <div class="step-node ${s3}"><strong>3. Human Review</strong>Approval: ${escapeHtml(
      t.approval_status
    )}</div>
        <div class="step-node ${s4}"><strong>4. Resolution</strong>${
      t.resolved_at ? "Resolved (UTC)" : "Open"
    }</div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="detail-label">Ticket ID</div>
            <div class="mono" style="font-size:0.95rem">${escapeHtml(t.ticket_id)}</div>
          </div>
          <div class="chips">
            ${renderPriorityBadge(t.priority)}
            ${renderStatusBadge(t.status)}
            ${renderApprovalBadge(t.approval_status)}
            ${renderSlaPill(t)}
          </div>
        </div>

        ${
          t.escalation_required
            ? `<div class="alert alert-error"><span class="alert-code">ESCALATED</span><div class="alert-body"><div class="alert-title">Human Escalation Triggered</div><div class="alert-desc">${escapeHtml(
                t.escalation_reason || "Escalated for human review"
              )}</div></div></div>`
            : ""
        }

        <div class="form-group">
          <div class="detail-label">Sanitized Description</div>
          <div class="resolution-box">${escapeHtml(t.description)}</div>
        </div>

        <div class="detail-grid" style="margin-bottom:1.2rem">
          <div class="detail-item">
            <div class="detail-label">Category &amp; Confidence</div>
            <div class="detail-val">${escapeHtml(t.category)} · ${Math.round(
      (t.confidence || 0) * 100
    )}%</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">Amount &amp; Currency</div>
            <div class="detail-val">${escapeHtml(t.amount)} ${escapeHtml(t.currency)}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">Affected Users / Outage</div>
            <div class="detail-val">${escapeHtml(t.affected_users)} · ${
      t.service_down ? "Service Down" : "Operational"
    }</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">Masked Card</div>
            <div class="detail-val mono">${escapeHtml(t.masked_card || "None")}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">Created (UTC)</div>
            <div class="detail-val">${formatUtcDisplay(t.created_at)}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">SLA Deadline (${escapeHtml(t.sla_hours)}h)</div>
            <div class="detail-val">${formatUtcDisplay(t.sla_deadline)}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">Resolved (UTC)</div>
            <div class="detail-val">${formatUtcDisplay(t.resolved_at)}</div>
          </div>
          <div class="detail-item">
            <div class="detail-label">Priority Reason</div>
            <div class="detail-val">${escapeHtml(t.priority_reason)}</div>
          </div>
        </div>

        <div class="grid-2" style="margin-bottom:1rem">
          <div class="detail-item gauge-wrap">
            <div id="detailConfGauge"></div>
            <div>
              <div class="detail-label">ML Classification Confidence</div>
              <div class="detail-val">${escapeHtml(t.category)}</div>
              <div class="muted" style="font-size:0.82rem">Minimum threshold: 60%</div>
            </div>
          </div>
          <div class="detail-item gauge-wrap">
            <div id="detailRelGauge"></div>
            <div>
              <div class="detail-label">RAG Knowledge Relevance</div>
              <div class="detail-val">${abstained ? "Abstained" : "Grounded"}</div>
              <div class="muted" style="font-size:0.82rem">Minimum threshold: 25%</div>
            </div>
          </div>
        </div>

        <div class="form-group">
          <div class="detail-label">RAG Grounded Resolution</div>
          ${
            abstained
              ? `<div class="alert alert-warning"><span class="alert-code">ABSTAIN</span><div class="alert-body"><div class="alert-title">INSUFFICIENT_KNOWLEDGE</div><div class="alert-desc">Unsupported guidance is withheld because knowledge relevance or citations did not meet policy thresholds.</div></div></div>`
              : `<div class="resolution-box">${escapeHtml(t.resolution)}</div>`
          }
        </div>

        <div>
          <div class="detail-label">Verified Citations</div>
          <div class="chips">${
            citations || '<span class="muted">No citations attached</span>'
          }</div>
        </div>
      </div>
      ${adminControlsHtml}
    `;

    renderGaugeRing("detailConfGauge", (t.confidence || 0) * 100, "Confidence", "#6366f1");
    renderGaugeRing(
      "detailRelGauge",
      (t.relevance_score || 0) * 100,
      "Relevance",
      abstained ? "#f59e0b" : "#10b981"
    );

    document.getElementById("updateStatusBtn")?.addEventListener("click", async () => {
      const nextStatus = document.getElementById("statusSelect").value;
      hideAlert("detailAlert");
      try {
        await apiRequest(`/api/tickets/${encodeURIComponent(ticketId)}/status`, {
          method: "PATCH",
          body: JSON.stringify({ status: nextStatus }),
        });
        showAlert(
          "detailAlert",
          {
            code: "HTTP 200",
            title: "Status Updated",
            description: `Ticket transitioned to '${nextStatus}' and logged to audit trail.`,
          },
          "success"
        );
        await loadTicket();
      } catch (err) {
        showAlert("detailAlert", err, "error");
      }
    });

    const handleApprovalClick = async (endpoint, label) => {
      const reason = document.getElementById("approvalReason")?.value.trim() || "";
      hideAlert("detailAlert");
      try {
        await apiRequest(`/api/tickets/${encodeURIComponent(ticketId)}/${endpoint}`, {
          method: "POST",
          body: JSON.stringify({ reason }),
        });
        showAlert(
          "detailAlert",
          {
            code: "HTTP 200",
            title: `Decision Recorded (${label})`,
            description: "Human approval decision saved in audit log.",
          },
          "success"
        );
        await loadTicket();
      } catch (err) {
        showAlert("detailAlert", err, "error");
      }
    };

    document
      .getElementById("approveBtn")
      ?.addEventListener("click", () => handleApprovalClick("approve", "approved"));
    document
      .getElementById("rejectBtn")
      ?.addEventListener("click", () => handleApprovalClick("reject", "rejected"));
  }

  await loadTicket();
}

async function initEscalationsPage() {
  const profile = await ensureAuthenticated({ adminOnly: false });
  if (!profile) return;

  const listEl = document.getElementById("escalationsList");
  const isAdmin = profile.role === "admin";

  async function loadEscalations() {
    hideAlert("escalationsAlert");
    try {
      const resp = await apiRequest("/api/tickets?status=escalated", {
        method: "GET",
      });
      const tickets = resp.tickets || [];

      const awaitingCount = tickets.filter(
        (t) => t.human_approval_required && t.approval_status === "pending"
      ).length;
      const p1Count = tickets.filter((t) => t.priority === "P1").length;
      animateMetricNumber("escTotal", tickets.length);
      animateMetricNumber("escAwaiting", awaitingCount);
      animateMetricNumber("escP1", p1Count);

      if (!tickets.length) {
        listEl.innerHTML = `<div class="card muted">No escalated tickets in queue.</div>`;
        return;
      }

      listEl.innerHTML = tickets
        .map((t) => {
          const awaiting =
            Boolean(t.human_approval_required) && t.approval_status === "pending";
          const controls =
            isAdmin && awaiting
              ? `
                <div style="display:flex;gap:0.55rem;flex-wrap:wrap;margin-top:0.95rem;align-items:center">
                  <input type="text" class="esc-reason-input" data-ticket-id="${escapeHtml(
                    t.ticket_id
                  )}" placeholder="Review note (optional)" style="max-width:320px" />
                  <button class="btn btn-success btn-sm esc-approve-btn" data-ticket-id="${escapeHtml(
                    t.ticket_id
                  )}" type="button">Approve</button>
                  <button class="btn btn-danger btn-sm esc-reject-btn" data-ticket-id="${escapeHtml(
                    t.ticket_id
                  )}" type="button">Reject</button>
                </div>
              `
              : "";

          return `
            <div class="escalation-card">
              <div class="card-header">
                <div>
                  <a class="mono" href="/tickets/${encodeURIComponent(
                    t.ticket_id
                  )}">${escapeHtml(t.ticket_id)}</a>
                  <span class="chip" style="margin-left:0.5rem">${escapeHtml(t.category)}</span>
                </div>
                <div class="chips">
                  ${renderPriorityBadge(t.priority)}
                  ${renderStatusBadge(t.status)}
                  ${renderApprovalBadge(t.approval_status)}
                  ${renderSlaPill(t)}
                </div>
              </div>
              <p style="margin:0.4rem 0 0.75rem">${escapeHtml(t.description)}</p>
              <div class="alert alert-error" style="margin-bottom:0.7rem">
                <span class="alert-code">REASON</span>
                <div class="alert-body">
                  <div class="alert-desc">${escapeHtml(
                    t.escalation_reason || "Requires human review"
                  )}</div>
                </div>
              </div>
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.6rem">
                <span class="muted" style="font-size:0.84rem">Amount: ${escapeHtml(
                  t.amount
                )} ${escapeHtml(t.currency)} · Created: ${formatUtcDisplay(
            t.created_at
          )}</span>
                <a class="btn btn-secondary btn-sm" href="/tickets/${encodeURIComponent(
                  t.ticket_id
                )}">Inspect Dossier</a>
              </div>
              ${controls}
            </div>
          `;
        })
        .join("");

      document.querySelectorAll(".esc-approve-btn, .esc-reject-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const tid = btn.dataset.ticketId;
          const action = btn.classList.contains("esc-approve-btn")
            ? "approve"
            : "reject";
          const noteInput = document.querySelector(
            `.esc-reason-input[data-ticket-id="${CSS.escape(tid)}"]`
          );
          const reason = noteInput ? noteInput.value.trim() : "";
          try {
            await apiRequest(`/api/tickets/${encodeURIComponent(tid)}/${action}`, {
              method: "POST",
              body: JSON.stringify({ reason }),
            });
            showAlert(
              "escalationsAlert",
              {
                code: "HTTP 200",
                title: `Ticket ${action === "approve" ? "Approved" : "Rejected"}`,
                description: `Decision recorded for ticket ${tid.slice(0, 8)}...`,
              },
              "success"
            );
            await loadEscalations();
          } catch (err) {
            showAlert("escalationsAlert", err, "error");
          }
        });
      });
    } catch (err) {
      showAlert("escalationsAlert", err, "error");
    }
  }

  document.getElementById("refreshEscBtn")?.addEventListener("click", loadEscalations);
  await loadEscalations();
}

document.addEventListener("DOMContentLoaded", () => {
  startUtcClock();
  const page = document.body.dataset.page;
  if (page === "login") initLoginPage();
  else if (page === "register") initRegisterPage();
  else if (page === "dashboard") initDashboardPage();
  else if (page === "submit") initSubmitPage();
  else if (page === "ticket_details") initTicketDetailsPage();
  else if (page === "escalations") initEscalationsPage();
});
