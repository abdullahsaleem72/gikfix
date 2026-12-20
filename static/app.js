/**
 * GIKFix Frontend SPA Logic
 * Student/Admin Registration with Default Locations, Separate Standard & Image
 * Complaint Flows with Auto-Fill + Manual Override, Dedicated AI / Stats / Test
 * Sections, Profile Settings, Slide-Over Detail Drawer, and 24/7 AI Concierge.
 */

let currentUser = null;
let authToken = localStorage.getItem("gikfix_token") || "";
let allTickets = [];
let activeTicketId = null;
let activeChipFilter = "all";
let activeStatsRange = "all";
let currentRating = 5;
let livePredictTimer = null;
let chatHistory = [];
let pendingChatImage = null; // { dataUrl, filename }
let activeModelLabel = "Gemini 3.8 Flash";

// Dedicated Image Complaint flow state
let imgFlowFileState = null; // { dataUrl, filename, sizeBytes, width, height }
let imgFlowVisionResult = null;

// AI Workspace state
let lastAiDraft = null;
let lastAiWorkspaceVision = null; // { dataUrl, filename, result }

// Canonical GIKI Campus Metadata (hydrated from /api/meta/locations)
let campusMeta = {
  hostels: [
    "Hostel 1", "Hostel 2", "Hostel 3", "Hostel 4", "Hostel 5", "Hostel 6",
    "Hostel 7", "Hostel 8", "Hostel 9", "Hostel 10", "Hostel 11", "Hostel 12",
    "Girls Hostel (New)", "Girls Hostel (Old)", "Graduate Hostel"
  ],
  faculty_buildings: [
    "New Academic Block",
    "Faculty of Computer Science and Engineering (FCSE)",
    "Faculty of Chemical and Materials Engineering (FMCE)",
    "Faculty of Mechanical Engineering (FME)",
    "Faculty of Electrical Engineering (FEE)",
    "Faculty of Engineering Sciences (FES)",
    "Faculty of Management Sciences (MGS)",
    "Administration Block",
    "Academic Block (ACB)",
    "Brabers Building",
    "Central Library",
    "Agha Hasan Abedi Auditorium",
    "Campus Estate & Maintenance Office"
  ],
  categories: [
    "Electrical", "Plumbing", "IT & Network", "Hostel & Furniture",
    "Hot Water / Geyser", "HVAC / Cooling", "Safety Hazard", "Lighting", "General Maintenance"
  ]
};

// Track current scope ('hostel' | 'faculty') for both complaint forms
const formScopes = { std: "hostel", img: "hostel" };

// QA Endpoint Inspector payload templates
const QA_ENDPOINT_TEMPLATES = {
  "POST /api/ai/live-predict": {
    text: "Electric wall socket sparking and smelling like burnt plastic in Hostel 8 Room 112",
    location_type: "Hostel Student Room",
    people_affected: "2-5"
  },
  "POST /api/ai/draft": {
    text: "Wi-Fi access point blinking red in CS Lab 2 and students cannot connect to eduroam",
    location_type: "Computer Lab / Academic Lab",
    location_details: "FCSE, CS Lab 2",
    people_affected: "26-100"
  },
  "POST /api/ai/duplicates": {
    text: "Wall socket sparking in Hostel 8 Room 112",
    location: "Hostel 8"
  },
  "POST /api/rag/query": {
    query: "How do I reset a tripped MCB breaker in my hostel room?",
    top_k: 3
  },
  "GET /api/ai/agent-status": null,
  "GET /api/vision/status": null,
  "POST /api/mcp": {
    jsonrpc: "2.0",
    id: 1,
    method: "tools/list",
    params: {}
  }
};

// ============================================================================
// INITIALIZATION
// ============================================================================
document.addEventListener("DOMContentLoaded", async () => {
  initTheme();
  initConfetti();
  await loadCampusMetadata();
  populateAllSelects();
  initDropzones();
  initKeyboardShortcuts();
  loadQaEndpointTemplate();
  checkGeminiAgentStatus();
  window.addEventListener("resize", () => positionNavActivePill());

  if (!authToken) {
    showLoginScreen();
  } else {
    await fetchCurrentUser();
  }
});

async function loadCampusMetadata() {
  try {
    const res = await fetch("/api/meta/locations");
    if (res.ok) {
      const data = await res.json();
      if (Array.isArray(data.hostels) && data.hostels.length) campusMeta.hostels = data.hostels;
      if (Array.isArray(data.faculty_buildings) && data.faculty_buildings.length) campusMeta.faculty_buildings = data.faculty_buildings;
      if (Array.isArray(data.categories) && data.categories.length) campusMeta.categories = data.categories;
    }
  } catch (e) {}
}

function populateSelect(elId, items, selectedVal = "") {
  const el = document.getElementById(elId);
  if (!el) return;
  el.innerHTML = items.map(v => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`).join("");
  if (selectedVal && items.includes(selectedVal)) {
    el.value = selectedVal;
  }
}

function populateAllSelects() {
  ["regHostel", "stdHostel", "imgHostel", "profHostel"].forEach(id => populateSelect(id, campusMeta.hostels));
  ["regFacultyBuilding", "stdFacultyBuilding", "imgFacultyBuilding", "profFacultyBuilding"].forEach(id => populateSelect(id, campusMeta.faculty_buildings));
  ["formCategory", "imgFormCategory"].forEach(id => populateSelect(id, campusMeta.categories));
}

// ============================================================================
// THEME, SHORTCUTS, DROPZONES, TOASTS & CONFETTI
// ============================================================================
function initTheme() {
  const saved = localStorage.getItem("gikfix_theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
  const btn = document.getElementById("themeToggleBtn");
  if (btn) btn.textContent = saved === "dark" ? "☀️ Light" : "🌙 Dark";
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") || "light";
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("gikfix_theme", next);
  const btn = document.getElementById("themeToggleBtn");
  if (btn) btn.textContent = next === "dark" ? "☀️ Light" : "🌙 Dark";
}

function initKeyboardShortcuts() {
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      const td = document.getElementById("ticketDrawer");
      const fm = document.getElementById("feedbackModal");
      const cd = document.getElementById("chatDrawer");
      if (td && td.classList.contains("open")) closeTicketModal();
      else if (fm && fm.style.display !== "none") closeFeedbackModal();
      else if (cd && !cd.classList.contains("hidden")) toggleChatDrawer(false);
    }
  });
}

function wireDropzone(elId, onValidFile) {
  const dz = document.getElementById(elId);
  if (!dz) return;
  ["dragenter", "dragover"].forEach(ev => dz.addEventListener(ev, (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach(ev => dz.addEventListener(ev, (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
  }));
  dz.addEventListener("drop", (e) => {
    const files = e.dataTransfer && e.dataTransfer.files;
    if (files && files[0]) {
      onValidFile(files[0]);
    }
  });
}

function initDropzones() {
  wireDropzone("imgFlowDropzone", (file) => processImgFlowFile(file));
  wireDropzone("aiImgDropzone", (file) => processAiWorkspaceImageFile(file));
  wireDropzone("chatDrawer", (file) => {
    if (file.type.startsWith("image/")) stageChatImageFile(file);
  });
}

function showToast(message, type = "teal") {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const toast = document.createElement("div");
  const cls = type === "error" ? "toast toast-error" : (type === "tomato" || type === "amber") ? "toast toast-tomato" : "toast";
  toast.className = cls;
  const icon = type === "error" ? "⛔" : (type === "tomato" || type === "amber") ? "🎯" : "✨";
  toast.innerHTML = `<span>${icon}</span> <span>${escapeHtml(message)}</span>`;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

let confettiCanvas, confettiCtx, confettiParticles = [], confettiAnimationRunning = false;
function initConfetti() {
  confettiCanvas = document.getElementById("confettiCanvas");
  if (!confettiCanvas) return;
  confettiCtx = confettiCanvas.getContext("2d");
  resizeConfettiCanvas();
  window.addEventListener("resize", resizeConfettiCanvas);
}
function resizeConfettiCanvas() {
  if (!confettiCanvas) return;
  confettiCanvas.width = window.innerWidth;
  confettiCanvas.height = window.innerHeight;
}
function fireConfettiBurst() {
  if (!confettiCanvas || !confettiCtx) return;
  const colors = ["#556B2F", "#6B8E23", "#84A98C", "#D97706", "#A3B18A", "#F8FAFC"];
  for (let i = 0; i < 80; i++) {
    confettiParticles.push({
      x: window.innerWidth / 2,
      y: window.innerHeight / 2 - 40,
      vx: (Math.random() - 0.5) * 15,
      vy: (Math.random() - 0.8) * 15,
      size: Math.random() * 7 + 4,
      color: colors[Math.floor(Math.random() * colors.length)],
      rotation: Math.random() * 360,
      vRot: (Math.random() - 0.5) * 10,
      alpha: 1
    });
  }
  if (!confettiAnimationRunning) {
    confettiAnimationRunning = true;
    requestAnimationFrame(renderConfetti);
  }
}
function renderConfetti() {
  if (!confettiCtx) return;
  confettiCtx.clearRect(0, 0, confettiCanvas.width, confettiCanvas.height);
  for (let i = confettiParticles.length - 1; i >= 0; i--) {
    const p = confettiParticles[i];
    p.x += p.vx;
    p.y += p.vy;
    p.vy += 0.35;
    p.rotation += p.vRot;
    p.alpha -= 0.013;
    if (p.alpha <= 0) {
      confettiParticles.splice(i, 1);
      continue;
    }
    confettiCtx.save();
    confettiCtx.globalAlpha = p.alpha;
    confettiCtx.translate(p.x, p.y);
    confettiCtx.rotate((p.rotation * Math.PI) / 180);
    confettiCtx.fillStyle = p.color;
    confettiCtx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size);
    confettiCtx.restore();
  }
  if (confettiParticles.length > 0) requestAnimationFrame(renderConfetti);
  else confettiAnimationRunning = false;
}
function triggerLogoAnimation() {
  fireConfettiBurst();
  showToast("GIKFix: Smart Campus Maintenance for GIKI", "teal");
}

// ============================================================================
// API HELPER
// ============================================================================
async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json" };
  if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
  const res = await fetch(path, { ...options, headers: { ...headers, ...(options.headers || {}) } });
  const body = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "/api/auth/login" && path !== "/api/auth/me" && path !== "/api/auth/register") {
    showLoginScreen("Your session expired. Please sign in again.");
  } else if (res.status === 403) {
    showToast(body.error || "Access denied for your role.", "error");
  }
  return body;
}

// ============================================================================
// AUTH: LOGIN, REGISTRATION (STUDENT + ADMIN) & PROFILE
// ============================================================================
function showLoginScreen(errMsg = "") {
  document.getElementById("loginScreen").style.display = "flex";
  document.getElementById("appMain").style.display = "none";
  setAuthError(errMsg);
}

function showAppScreen() {
  document.getElementById("loginScreen").style.display = "none";
  document.getElementById("appMain").style.display = "block";
  requestAnimationFrame(() => positionNavActivePill());
}

function setAuthError(msg) {
  const errBox = document.getElementById("loginErrorBox");
  if (!errBox) return;
  if (msg) {
    errBox.textContent = msg;
    errBox.style.display = "block";
  } else {
    errBox.style.display = "none";
  }
}

function switchAuthMode(mode) {
  setAuthError("");
  const isReg = mode === "register";
  document.getElementById("loginForm").style.display = isReg ? "none" : "block";
  document.getElementById("registerForm").style.display = isReg ? "block" : "none";
  document.getElementById("authTabLogin").classList.toggle("active", !isReg);
  document.getElementById("authTabRegister").classList.toggle("active", isReg);
}

function selectRegisterRole(role) {
  const isAdmin = role === "admin";
  document.getElementById("regRole").value = isAdmin ? "admin" : "student";
  document.getElementById("regRoleStudentBtn").classList.toggle("active", !isAdmin);
  document.getElementById("regRoleAdminBtn").classList.toggle("active", isAdmin);
  document.getElementById("regStudentFields").style.display = isAdmin ? "none" : "grid";
  document.getElementById("regAdminFields").style.display = isAdmin ? "grid" : "none";
  document.getElementById("regIdLabel").textContent = isAdmin ? "Admin / Employee ID *" : "Registration No *";
  document.getElementById("regIdNo").placeholder = isAdmin ? "e.g. ADMIN-02" : "e.g. 2025104";
}

function fillDemoCreds(regNo) {
  switchAuthMode("login");
  document.getElementById("loginIdentifier").value = regNo;
  document.getElementById("loginPassword").value = "123456";
  setAuthError("");
  showToast(`Autofilled ${regNo} — click Sign In!`, "teal");
}

async function handleLoginSubmit(e) {
  e.preventDefault();
  const btn = document.getElementById("loginSubmitBtn");
  const identifier = document.getElementById("loginIdentifier").value.trim();
  const password = document.getElementById("loginPassword").value;

  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-inline"></span> Signing in...`;
  setAuthError("");

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifier, password })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.token) {
      setAuthError(data.error || "Invalid credentials");
      showToast(data.error || "Invalid credentials", "error");
      return;
    }

    await finishAuthSuccess(data.token, data.user);
    document.getElementById("loginPassword").value = "";
  } catch (err) {
    setAuthError("Network error while signing in.");
  } finally {
    btn.disabled = false;
    btn.textContent = "🔐 Sign In";
  }
}

async function handleRegisterSubmit(e) {
  e.preventDefault();
  setAuthError("");
  const role = document.getElementById("regRole").value;
  const name = document.getElementById("regFullName").value.trim();
  const reg_no = document.getElementById("regIdNo").value.trim();
  const email = document.getElementById("regEmail").value.trim();
  const password = document.getElementById("regPassword").value;

  const payload = { role, name, reg_no, email, password };
  if (role === "student") {
    payload.hostel = document.getElementById("regHostel").value;
    payload.room_number = document.getElementById("regRoomNumber").value.trim();
    if (!payload.hostel || !payload.room_number) {
      setAuthError("Students must select their default Hostel and enter a Room Number.");
      return;
    }
  } else {
    payload.faculty_building = document.getElementById("regFacultyBuilding").value;
    payload.office_number = document.getElementById("regOfficeNumber").value.trim();
    if (!payload.faculty_building || !payload.office_number) {
      setAuthError("Admins must select their Faculty/Admin Building and enter an Office Number.");
      return;
    }
  }

  if (!name || !reg_no || !email || password.length < 6) {
    setAuthError("Please fill all required fields (password must be at least 6 characters).");
    return;
  }

  const btn = document.getElementById("registerSubmitBtn");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-inline"></span> Creating account...`;

  try {
    const res = await fetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.token) {
      setAuthError(data.error || "Registration failed.");
      showToast(data.error || "Registration failed", "error");
      return;
    }

    fireConfettiBurst();
    document.getElementById("registerForm").reset();
    selectRegisterRole("student");
    await finishAuthSuccess(data.token, data.user);
    showToast(`Account created! Default location saved: ${data.user.default_location?.formatted || "Ready"}`, "teal");
  } catch (err) {
    setAuthError("Network error while creating account.");
  } finally {
    btn.disabled = false;
    btn.textContent = "🚀 Create Account & Sign In";
  }
}

async function finishAuthSuccess(token, user) {
  authToken = token;
  localStorage.setItem("gikfix_token", authToken);
  currentUser = user;
  updateUserUI();
  applyDefaultLocationToForm("std");
  applyDefaultLocationToForm("img");
  populateProfileForm();
  showAppScreen();
  await loadTickets();
  switchTab("complaints");
}

async function handleLogout() {
  try {
    if (authToken) {
      await fetch("/api/auth/logout", {
        method: "POST",
        headers: { "Authorization": `Bearer ${authToken}` }
      });
    }
  } catch (e) {}
  authToken = "";
  currentUser = null;
  allTickets = [];
  localStorage.removeItem("gikfix_token");
  document.getElementById("currentUserName").textContent = "Not signed in";
  document.getElementById("currentUserRole").textContent = "Guest";
  document.getElementById("currentUserDefaultLoc").textContent = "";
  showLoginScreen();
  showToast("Signed out and session revoked.", "teal");
}

async function fetchCurrentUser() {
  try {
    const data = await api("/api/auth/me");
    if (data.user) {
      currentUser = data.user;
      updateUserUI();
      applyDefaultLocationToForm("std");
      applyDefaultLocationToForm("img");
      populateProfileForm();
      showAppScreen();
      await loadTickets();
    } else {
      authToken = "";
      localStorage.removeItem("gikfix_token");
      showLoginScreen();
    }
  } catch (e) {
    showLoginScreen();
  }
}

function getFormattedDefaultLocation(user = currentUser) {
  if (!user) return "Not set";
  if (user.default_location && user.default_location.formatted) return user.default_location.formatted;
  if (user.role === "Student" && user.hostel) {
    return user.room_number ? `${user.hostel}, Room ${user.room_number}` : user.hostel;
  }
  if (user.faculty_building) {
    return user.office_number ? `${user.faculty_building}, Office ${user.office_number}` : user.faculty_building;
  }
  return "Not set yet — configure in Profile";
}

function updateUserUI() {
  if (!currentUser) return;
  const defaultLocText = getFormattedDefaultLocation(currentUser);
  document.getElementById("currentUserName").textContent = currentUser.name;
  document.getElementById("currentUserRole").textContent = currentUser.role;
  const locEl = document.getElementById("currentUserDefaultLoc");
  if (locEl) locEl.textContent = defaultLocText;

  const sideLoc = document.getElementById("sidebarDefaultLocText");
  if (sideLoc) sideLoc.textContent = defaultLocText;

  const workerTab = document.getElementById("workerTabBtn");
  if (workerTab) {
    workerTab.style.display = (currentUser.role === "Worker" || currentUser.role === "Admin") ? "flex" : "none";
    if (currentUser.department) {
      document.getElementById("workerDeptIndicator").textContent = `${currentUser.department} Department`;
    }
  }

  const banner = document.getElementById("roleBanner");
  if (banner) {
    const roleDescriptions = {
      Student: "Student Workspace • Auto-fills your saved Hostel & Room; override anytime for cross-campus issues.",
      Faculty: "Faculty Workspace • Auto-fills your Faculty Building & Office; override anytime for labs or halls.",
      Staff: "Staff Workspace • Auto-fills your saved building & office for rapid facility reporting.",
      Worker: `Technician Workspace (${currentUser.department || "General"}) • Manage assigned department work orders.`,
      Admin: "Admin Workspace • Full campus visibility, real-time analytics, and auto-filled Admin Office defaults."
    };
    banner.innerHTML = `
      <div>
        <strong style="color: var(--teal);">${escapeHtml(currentUser.role)} Portal</strong>
        <span style="color: var(--text-muted); margin-left: 0.45rem;">${escapeHtml(roleDescriptions[currentUser.role] || "")}</span>
      </div>
      <div style="display: flex; gap: 0.45rem; align-items: center; flex-wrap: wrap;">
        <span class="badge badge-default-loc">📍 Default: ${escapeHtml(defaultLocText)}</span>
        <span class="badge badge-dept">ID: ${escapeHtml(currentUser.reg_no || "")}</span>
      </div>
    `;
  }
}

// ============================================================================
// PROFILE / SETTINGS VIEW
// ============================================================================
function populateProfileForm() {
  if (!currentUser) return;
  document.getElementById("profRegNo").value = currentUser.reg_no || "";
  document.getElementById("profRole").value = currentUser.role || "";
  document.getElementById("profName").value = currentUser.name || "";
  document.getElementById("profEmail").value = currentUser.email || "";

  const isStudent = currentUser.role === "Student";
  document.getElementById("profStudentLocGroup").style.display = isStudent ? "block" : "none";
  document.getElementById("profAdminLocGroup").style.display = isStudent ? "none" : "block";

  if (currentUser.hostel) {
    ensureSelectOption("profHostel", currentUser.hostel);
    document.getElementById("profHostel").value = currentUser.hostel;
  }
  document.getElementById("profRoomNumber").value = currentUser.room_number || "";

  if (currentUser.faculty_building) {
    ensureSelectOption("profFacultyBuilding", currentUser.faculty_building);
    document.getElementById("profFacultyBuilding").value = currentUser.faculty_building;
  }
  document.getElementById("profOfficeNumber").value = currentUser.office_number || "";
  updateProfilePreview();
}

function updateProfilePreview() {
  if (!currentUser) return;
  const preview = document.getElementById("profileLivePreviewText");
  if (!preview) return;
  if (currentUser.role === "Student") {
    const h = document.getElementById("profHostel").value;
    const r = document.getElementById("profRoomNumber").value.trim();
    preview.textContent = r ? `${h}, Room ${r}` : h;
  } else {
    const b = document.getElementById("profFacultyBuilding").value;
    const o = document.getElementById("profOfficeNumber").value.trim();
    preview.textContent = o ? `${b}, Office ${o}` : b;
  }
}

async function handleProfileSave(e) {
  e.preventDefault();
  if (!currentUser) return;
  const errEl = document.getElementById("profileErrBox");
  errEl.classList.remove("visible");

  const name = document.getElementById("profName").value.trim();
  const payload = { name };
  if (currentUser.role === "Student") {
    payload.hostel = document.getElementById("profHostel").value;
    payload.room_number = document.getElementById("profRoomNumber").value.trim();
    if (!payload.hostel || !payload.room_number) {
      errEl.textContent = "Please provide both your Default Hostel and Room Number.";
      errEl.classList.add("visible");
      return;
    }
  } else {
    payload.faculty_building = document.getElementById("profFacultyBuilding").value;
    payload.office_number = document.getElementById("profOfficeNumber").value.trim();
    if (currentUser.role === "Admin" && (!payload.faculty_building || !payload.office_number)) {
      errEl.textContent = "Please provide both your Faculty/Admin Building and Office Number.";
      errEl.classList.add("visible");
      return;
    }
  }

  const btn = document.getElementById("saveProfileBtn");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-inline"></span> Saving...`;
  try {
    const data = await api("/api/profile", {
      method: "PUT",
      body: JSON.stringify(payload)
    });
    if (data.user) {
      currentUser = data.user;
      updateUserUI();
      applyDefaultLocationToForm("std");
      applyDefaultLocationToForm("img");
      populateProfileForm();
      showToast(`Saved default location: ${getFormattedDefaultLocation(currentUser)}`, "teal");
    } else {
      errEl.textContent = data.error || "Could not update profile.";
      errEl.classList.add("visible");
    }
  } catch (err) {
    showToast("Network error saving profile.", "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "💾 Save Profile & Default Location";
  }
}

// ============================================================================
// NAVIGATION TABS
// ============================================================================
function positionNavActivePill() {
  const nav = document.getElementById("mainNavTabs");
  const pill = document.getElementById("navActivePill");
  if (!nav || !pill) return;
  const activeBtn = nav.querySelector(".tab-btn.active");
  if (!activeBtn || activeBtn.style.display === "none") {
    pill.style.opacity = "0";
    return;
  }
  pill.style.width = `${activeBtn.offsetWidth}px`;
  pill.style.transform = `translateX(${activeBtn.offsetLeft}px)`;
  pill.style.opacity = "1";
}

function switchTab(tabId) {
  document.querySelectorAll(".nav-tabs .tab-btn").forEach(btn => {
    btn.classList.toggle("active", btn.getAttribute("data-tab") === tabId);
  });
  document.querySelectorAll("section[id^='tab-']").forEach(sec => sec.style.display = "none");

  const activeSec = document.getElementById(`tab-${tabId}`);
  if (activeSec) activeSec.style.display = "block";
  requestAnimationFrame(() => positionNavActivePill());

  if (tabId === "complaints") {
    loadTickets();
  } else if (tabId === "submit") {
    evaluateOverrideState("std");
  } else if (tabId === "submit-image") {
    evaluateOverrideState("img");
  } else if (tabId === "stats") {
    loadStats();
  } else if (tabId === "worker") {
    renderWorkerTickets();
  } else if (tabId === "ai") {
    demoLoadSubagents();
  } else if (tabId === "test") {
    runHealthCheck();
    renderInitialChecklist();
  } else if (tabId === "profile") {
    populateProfileForm();
  }
}

// ============================================================================
// SHARED SMART LOCATION AUTO-FILL & MANUAL OVERRIDE ENGINE (std + img)
// ============================================================================
function ensureSelectOption(selectId, value) {
  const el = document.getElementById(selectId);
  if (!el || !value) return;
  const exists = Array.from(el.options).some(opt => opt.value === value);
  if (!exists) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = value;
    el.appendChild(opt);
  }
}

function setFormLocationScope(prefix, scope) {
  formScopes[prefix] = scope === "faculty" ? "faculty" : "hostel";
  const isFaculty = formScopes[prefix] === "faculty";
  document.getElementById(`${prefix}ScopeHostelBtn`).classList.toggle("active", !isFaculty);
  document.getElementById(`${prefix}ScopeFacultyBtn`).classList.toggle("active", isFaculty);
  document.getElementById(`${prefix}HostelFields`).style.display = isFaculty ? "none" : "grid";
  document.getElementById(`${prefix}FacultyFields`).style.display = isFaculty ? "grid" : "none";

  const areaSelect = document.getElementById(prefix === "std" ? "formLocationType" : "imgFormLocationType");
  if (areaSelect) {
    if (isFaculty && areaSelect.value.startsWith("Hostel")) {
      areaSelect.value = "Faculty / Admin Office";
    } else if (!isFaculty && areaSelect.value === "Faculty / Admin Office") {
      areaSelect.value = "Hostel Student Room";
    }
  }
  onLocationFieldChange(prefix);
}

function applyDefaultLocationToForm(prefix) {
  if (!currentUser) return;
  const isStudent = currentUser.role === "Student";
  if (isStudent) {
    setFormLocationScope(prefix, "hostel");
    if (currentUser.hostel) {
      ensureSelectOption(`${prefix}Hostel`, currentUser.hostel);
      document.getElementById(`${prefix}Hostel`).value = currentUser.hostel;
    }
    document.getElementById(`${prefix}Room`).value = currentUser.room_number || "";
    const areaSelect = document.getElementById(prefix === "std" ? "formLocationType" : "imgFormLocationType");
    if (areaSelect) areaSelect.value = "Hostel Student Room";
  } else {
    setFormLocationScope(prefix, "faculty");
    if (currentUser.faculty_building) {
      ensureSelectOption(`${prefix}FacultyBuilding`, currentUser.faculty_building);
      document.getElementById(`${prefix}FacultyBuilding`).value = currentUser.faculty_building;
    }
    document.getElementById(`${prefix}Office`).value = currentUser.office_number || "";
    const areaSelect = document.getElementById(prefix === "std" ? "formLocationType" : "imgFormLocationType");
    if (areaSelect) areaSelect.value = "Faculty / Admin Office";
  }
  evaluateOverrideState(prefix);
}

function normLoc(s) {
  return String(s || "").trim().replace(/\s+/g, " ").toLowerCase();
}

function computeFormLocationPayload(prefix) {
  const scope = formScopes[prefix];
  const hostel = document.getElementById(`${prefix}Hostel`).value;
  const room = document.getElementById(`${prefix}Room`).value.trim();
  const building = document.getElementById(`${prefix}FacultyBuilding`).value;
  const office = document.getElementById(`${prefix}Office`).value.trim();
  const areaType = document.getElementById(prefix === "std" ? "formLocationType" : "imgFormLocationType").value;

  const isCustom = isLocationOverridden(prefix);
  const details = scope === "hostel"
    ? (room ? `${hostel}, Room ${room}` : hostel)
    : (office ? `${building}, Office ${office}` : building);

  return {
    location_scope: scope,
    location_type: areaType,
    location_details: details,
    target_hostel: scope === "hostel" ? hostel : null,
    target_room_number: scope === "hostel" ? room : null,
    target_faculty_building: scope === "faculty" ? building : null,
    target_office_number: scope === "faculty" ? office : null,
    is_custom_location: isCustom,
    valid: scope === "hostel" ? Boolean(hostel && room) : Boolean(building && office)
  };
}

function isLocationOverridden(prefix) {
  if (!currentUser) return false;
  const scope = formScopes[prefix];
  const hostel = document.getElementById(`${prefix}Hostel`).value;
  const room = document.getElementById(`${prefix}Room`).value.trim();
  const building = document.getElementById(`${prefix}FacultyBuilding`).value;
  const office = document.getElementById(`${prefix}Office`).value.trim();

  if (currentUser.role === "Student") {
    if (!currentUser.hostel) return false;
    return !(
      scope === "hostel" &&
      normLoc(hostel) === normLoc(currentUser.hostel) &&
      normLoc(room) === normLoc(currentUser.room_number)
    );
  }
  if (!currentUser.faculty_building) return false;
  return !(
    scope === "faculty" &&
    normLoc(building) === normLoc(currentUser.faculty_building) &&
    normLoc(office) === normLoc(currentUser.office_number)
  );
}

function evaluateOverrideState(prefix) {
  const box = document.getElementById(`${prefix}LocationBox`);
  const badge = document.getElementById(`${prefix}LocStatusBadge`);
  const resetBtn = document.getElementById(`${prefix}ResetLocBtn`);
  if (!box || !badge) return;

  const overridden = isLocationOverridden(prefix);
  box.classList.toggle("is-override", overridden);
  box.classList.toggle("is-default", !overridden);

  if (overridden) {
    badge.className = "badge badge-override-loc";
    badge.textContent = "📍 Custom Location Override";
    if (resetBtn) resetBtn.style.display = "inline-flex";
  } else {
    badge.className = "badge badge-default-loc";
    badge.textContent = "✓ Using Saved Default";
    if (resetBtn) resetBtn.style.display = "none";
  }
}

function onLocationFieldChange(prefix) {
  clearFieldError(`${prefix}LocErr`);
  evaluateOverrideState(prefix);
  if (prefix === "std") triggerAIPrediction();
}

function clearFieldError(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove("visible");
}

function showFieldError(id, msg) {
  const el = document.getElementById(id);
  if (!el) return;
  if (msg) el.textContent = msg;
  el.classList.add("visible");
}

// ============================================================================
// COMPLAINTS LIST, FILTERING & SLIDE-OVER DETAIL DRAWER
// ============================================================================
async function loadTickets() {
  const container = document.getElementById("ticketsListContainer");
  if (container && allTickets.length === 0) {
    container.innerHTML = [1, 2, 3].map(() => `<div class="skeleton" style="height: 118px; margin-bottom: 0.9rem;"></div>`).join("");
  }
  try {
    const data = await api("/api/tickets");
    if (data.error && !data.tickets) {
      allTickets = [];
      renderTickets([]);
      return;
    }
    allTickets = data.tickets || [];
    document.getElementById("ticketCountBadge").textContent = allTickets.length;
    requestAnimationFrame(() => positionNavActivePill());
    filterTickets();
    renderWorkerTickets();
  } catch (e) {
    showToast("Failed to load complaints", "error");
  }
}

function setTicketChipFilter(chip, btnEl) {
  activeChipFilter = chip;
  document.querySelectorAll(".filter-chip").forEach(b => b.classList.remove("active"));
  if (btnEl) btnEl.classList.add("active");
  filterTickets();
}

function filterTickets() {
  const query = (document.getElementById("searchInput")?.value || "").toLowerCase().trim();
  const dept = document.getElementById("filterDept")?.value || "";
  const status = document.getElementById("filterStatus")?.value || "";
  const prio = document.getElementById("filterPriority")?.value || "";

  const filtered = allTickets.filter(t => {
    const matchesQuery = !query ||
      (t.title || "").toLowerCase().includes(query) ||
      (t.description || "").toLowerCase().includes(query) ||
      (t.location_details || "").toLowerCase().includes(query) ||
      (t.ticket_code || "").toLowerCase().includes(query) ||
      (t.category || "").toLowerCase().includes(query);
    const matchesDept = !dept || t.department === dept;
    const matchesStatus = !status || t.status === status;
    const matchesPrio = !prio || t.priority === prio;

    let matchesChip = true;
    if (activeChipFilter === "default") matchesChip = !t.is_custom_location;
    else if (activeChipFilter === "custom") matchesChip = Boolean(t.is_custom_location);
    else if (activeChipFilter === "image") matchesChip = t.submission_mode === "image" || Boolean(t.photo_url);

    return matchesQuery && matchesDept && matchesStatus && matchesPrio && matchesChip;
  });

  const note = document.getElementById("filteredCountNote");
  if (note) note.textContent = `Showing ${filtered.length} of ${allTickets.length}`;
  renderTickets(filtered);
}

function renderTickets(tickets) {
  const container = document.getElementById("ticketsListContainer");
  if (!container) return;
  if (!tickets || tickets.length === 0) {
    container.innerHTML = `
      <div class="card" style="text-align: center; padding: 2.8rem 1.5rem;">
        <div style="font-size: 2.6rem; margin-bottom: 0.65rem;">📂</div>
        <h3 style="font-size: 1.1rem; font-weight: 800;">No complaints match the current filters</h3>
        <p style="font-size: 0.85rem; color: var(--text-dim); margin: 0.35rem 0 1rem;">
          Try clearing filters or submit a new campus complaint.
        </p>
        <div style="display: flex; justify-content: center; gap: 0.6rem; flex-wrap: wrap;">
          <button class="btn btn-primary btn-sm" onclick="switchTab('submit')">📝 Standard Complaint</button>
          <button class="btn btn-tomato btn-sm" onclick="switchTab('submit-image')">📷 Image Complaint</button>
        </div>
      </div>
    `;
    return;
  }

  container.innerHTML = tickets.map(t => {
    const prioClass = `badge-${(t.priority || "medium").toLowerCase()}`;
    const statusClass = `status-${(t.status || "Submitted").replace(/\s+/g, "")}`;
    const isCritical = t.priority === "Critical" ? "critical-prio" : "";
    const locBadge = t.is_custom_location
      ? `<span class="badge badge-override-loc" title="Reporter overrode their saved default location">📍 Custom Override</span>`
      : `<span class="badge badge-default-loc" title="Submitted using reporter's saved default profile location">✓ Saved Default</span>`;
    const imgBadge = (t.submission_mode === "image" || t.photo_url)
      ? `<span class="badge badge-image-mode">📷 Image</span>`
      : "";

    return `
      <div class="ticket-card ${isCritical}" onclick="openTicketModal(${t.id})">
        <div class="ticket-header">
          <div style="display: flex; align-items: center; gap: 0.45rem; flex-wrap: wrap;">
            <span class="ticket-code">${escapeHtml(t.ticket_code)}</span>
            <span class="badge ${prioClass}">${escapeHtml(t.priority)}</span>
            <span class="badge badge-dept">${escapeHtml(t.department)}</span>
            ${locBadge}
            ${imgBadge}
          </div>
          <span class="badge ${statusClass}">${escapeHtml(t.status)}</span>
        </div>
        <div class="ticket-title">${escapeHtml(t.title)}</div>
        <div class="ticket-desc">${escapeHtml(t.description)}</div>
        <div class="ticket-footer">
          <div>📍 <strong>${escapeHtml(t.location_details)}</strong> <span style="opacity:0.75;">(${escapeHtml(t.category || "Maintenance")})</span></div>
          <div>👤 ${escapeHtml(t.reporter_name)} <span style="opacity:0.75;">(${escapeHtml(t.reporter_role)})</span> • ${formatDate(t.created_at)}</div>
        </div>
      </div>
    `;
  }).join("");
}

// ============================================================================
// STANDARD COMPLAINT SUBMISSION + LIVE AI PREVIEW
// ============================================================================
function triggerAIPrediction() {
  clearTimeout(livePredictTimer);
  livePredictTimer = setTimeout(async () => {
    const title = document.getElementById("formTitle").value;
    const desc = document.getElementById("formDescription").value;
    const locationType = document.getElementById("formLocationType").value;
    const peopleAffected = document.getElementById("formPeopleAffected").value;
    const fullText = `${title} ${desc}`.trim();
    if (fullText.length < 5) return;

    try {
      const data = await api("/api/ai/live-predict", {
        method: "POST",
        body: JSON.stringify({ text: fullText, location_type: locationType, people_affected: peopleAffected })
      });
      if (data.routing && data.prioritization) {
        updateAIPanel(data.routing, data.prioritization);
      }
    } catch (e) {}
  }, 220);
}

function updateAIPanel(routing, prio) {
  document.getElementById("aiDeptPreview").textContent = routing.department;
  document.getElementById("aiConfidenceBadge").textContent = `${Math.round(routing.confidence * 100)}% Conf`;

  const engineBadge = document.getElementById("aiEngineBadge");
  if (engineBadge) {
    const isLive = (routing.powered_by && routing.powered_by.includes("Gemini")) || (prio.powered_by && prio.powered_by.includes("Gemini"));
    engineBadge.textContent = isLive ? `✨ ${activeModelLabel} Active` : `${activeModelLabel} Hybrid`;
    engineBadge.style.background = isLive ? "var(--teal)" : "var(--primary)";
  }

  const prioBadge = document.getElementById("aiPriorityBadge");
  prioBadge.textContent = prio.priority;
  prioBadge.className = `badge badge-${prio.priority.toLowerCase()}`;

  document.getElementById("aiScorePreview").textContent = `${prio.priority_score} / 100`;
  document.getElementById("aiSLAPreview").textContent = `${prio.sla_hours} Hours`;

  const keywordsContainer = document.getElementById("aiKeywordsTags");
  const matches = (prio.breakdown && prio.breakdown.matched_keywords) || [];
  keywordsContainer.innerHTML = matches.length
    ? matches.map(m => `<span class="badge badge-low">${escapeHtml(m.keyword)}</span>`).join("")
    : `<span style="font-size: 0.78rem; color: var(--text-dim);">Standard routine terms</span>`;

  const reviewNotice = document.getElementById("aiReviewNotice");
  if (routing.flagged_for_review) {
    reviewNotice.style.display = "block";
    reviewNotice.textContent = `⚠️ Flagged for Admin review: ${routing.review_reason}`;
  } else {
    reviewNotice.style.display = "none";
  }
}

async function handleTicketSubmit(e) {
  e.preventDefault();
  const title = document.getElementById("formTitle").value.trim();
  const description = document.getElementById("formDescription").value.trim();
  const category = document.getElementById("formCategory").value;
  const people_affected = document.getElementById("formPeopleAffected").value;
  const loc = computeFormLocationPayload("std");

  let valid = true;
  if (title.length < 5) { showFieldError("formTitleErr"); valid = false; }
  if (description.length < 8) { showFieldError("formDescErr"); valid = false; }
  if (!loc.valid) { showFieldError("stdLocErr"); valid = false; }
  if (!valid) {
    showToast("Please complete the highlighted fields before submitting.", "error");
    return;
  }

  const submitBtn = document.getElementById("submitBtn");
  submitBtn.disabled = true;
  submitBtn.innerHTML = `<span class="spinner-inline"></span> Routing & Dispatching...`;

  try {
    const res = await api("/api/tickets", {
      method: "POST",
      body: JSON.stringify({
        title,
        description,
        category,
        people_affected,
        submission_mode: "standard",
        ...loc
      })
    });

    if (res.ticket) {
      fireConfettiBurst();
      const locNote = res.ticket.is_custom_location ? "Custom Override" : "Saved Default";
      showToast(`Ticket ${res.ticket.ticket_code} dispatched (${locNote} • ${res.ticket.department})`, "teal");
      resetForm();
      switchTab("complaints");
      await loadTickets();
    } else {
      showToast(res.error || "Failed to create ticket", "error");
    }
  } catch (err) {
    showToast("Network error creating ticket", "error");
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "🚀 Dispatch Standard Complaint";
  }
}

function resetForm() {
  document.getElementById("ticketForm").reset();
  ["formTitleErr", "formDescErr", "stdLocErr"].forEach(clearFieldError);
  applyDefaultLocationToForm("std");
}

// ============================================================================
// DEDICATED IMAGE COMPLAINT SUBMISSION FLOW
// ============================================================================
function handleImgFlowFile(input) {
  if (input.files && input.files[0]) {
    processImgFlowFile(input.files[0]);
  }
}

function processImgFlowFile(file) {
  clearFieldError("imgFlowFileErr");
  const allowedTypes = ["image/png", "image/jpeg", "image/webp", "image/gif"];
  if (!file.type || (!allowedTypes.includes(file.type) && !file.type.startsWith("image/"))) {
    showFieldError("imgFlowFileErr", "Unsupported file type. Please upload a PNG, JPG, or WEBP image.");
    showToast("Unsupported image format.", "error");
    return;
  }
  const maxBytes = 8 * 1024 * 1024;
  if (file.size > maxBytes) {
    showFieldError("imgFlowFileErr", "Image exceeds the 8 MB limit. Please upload a smaller photo.");
    showToast("Image exceeds 8 MB limit.", "error");
    return;
  }

  const reader = new FileReader();
  reader.onload = (e) => {
    const dataUrl = e.target.result;
    const probe = new Image();
    probe.onload = () => {
      imgFlowFileState = {
        dataUrl,
        filename: file.name || "camera-capture.jpg",
        sizeBytes: file.size,
        width: probe.naturalWidth,
        height: probe.naturalHeight
      };
      renderImgFlowPreview();
      runImageFlowVisionAnalysis();
    };
    probe.onerror = () => {
      showFieldError("imgFlowFileErr", "Could not decode image file.");
    };
    probe.src = dataUrl;
  };
  reader.readAsDataURL(file);
}

function renderImgFlowPreview() {
  if (!imgFlowFileState) return;
  document.getElementById("imgFlowPreviewImg").src = imgFlowFileState.dataUrl;
  document.getElementById("imgFlowMetaText").textContent =
    `${imgFlowFileState.filename} • ${(imgFlowFileState.sizeBytes / 1024).toFixed(1)} KB • ${imgFlowFileState.width}×${imgFlowFileState.height}px`;
  document.getElementById("imgFlowPreviewStage").style.display = "block";
}

function clearImgFlowPhoto() {
  imgFlowFileState = null;
  imgFlowVisionResult = null;
  document.getElementById("imgFlowPreviewStage").style.display = "none";
  document.getElementById("imgFlowPreviewImg").src = "";
  document.getElementById("imgFlowFileInput").value = "";
  document.getElementById("imgFlowCameraInput").value = "";
  document.getElementById("imgVisionConfBadge").textContent = "Waiting for photo";
  document.getElementById("imgVisionPanelBody").innerHTML =
    "Attach a photo on the left to automatically run <strong>YOLO object detection → VisionTriageSubAgent</strong> and pre-fill issue metadata.";
}

async function runImageFlowVisionAnalysis() {
  if (!imgFlowFileState) return;
  const badge = document.getElementById("imgVisionConfBadge");
  const body = document.getElementById("imgVisionPanelBody");
  badge.innerHTML = `<span class="spinner-inline"></span> Analyzing...`;
  body.innerHTML = `<div class="skeleton" style="height: 84px;"></div>`;

  try {
    const existingTitle = document.getElementById("imgFormTitle").value.trim();
    const existingDesc = document.getElementById("imgFormDescription").value.trim();
    const res = await api("/api/vision/analyze", {
      method: "POST",
      body: JSON.stringify({
        image_data: imgFlowFileState.dataUrl,
        image_filename: imgFlowFileState.filename,
        message: `${existingTitle} ${existingDesc}`.trim() || "Analyze this campus maintenance fault photo."
      })
    });
    imgFlowVisionResult = res;

    const dept = res.routing?.department || res.ticket_data?.department || "Electrical";
    const prio = res.prioritization?.priority || res.ticket_data?.priority || "Medium";
    const conf = Math.round((res.routing?.confidence || 0.85) * 100);
    badge.textContent = `${dept} • ${conf}%`;

    const dets = (res.vision && res.vision.detections) || [];
    const detsHtml = dets.length
      ? dets.slice(0, 6).map(d => `<span class="detection-chip">${escapeHtml(d.label)} ${Math.round(d.confidence * 100)}%</span>`).join("")
      : `<span style="color: var(--text-dim);">${escapeHtml(res.vision?.summary || "Visual inspection complete")}</span>`;

    body.innerHTML = `
      <div style="display:flex; gap:0.4rem; flex-wrap:wrap; margin-bottom:0.65rem;">
        <span class="badge badge-dept">${escapeHtml(dept)}</span>
        <span class="badge badge-${prio.toLowerCase()}">${escapeHtml(prio)}</span>
        <span class="badge badge-yolo">YOLO: ${escapeHtml(res.vision?.status || "ready")}</span>
      </div>
      <div style="margin-bottom:0.65rem;">${detsHtml}</div>
      <div class="glass-inset" style="font-size:0.82rem; color:var(--text-main);">
        ${formatMarkdown((res.reply || "Photo analyzed and ready for submission.").slice(0, 360))}
      </div>
    `;

    // Gently pre-fill category, title, description from trained YOLO fault profile or AI triage
    const fp = res.vision?.fault_profile;
    const deptToCat = { Electrical: "Electrical", Plumbing: "Plumbing", IT: "IT & Network", Hostel: "Hostel & Furniture" };
    const chosenCat = fp?.category || res.ticket_data?.category || deptToCat[dept];
    if (chosenCat) {
      ensureSelectOption("imgFormCategory", chosenCat);
      document.getElementById("imgFormCategory").value = chosenCat;
    }
    if (!existingTitle) {
      const suggestedTitle = res.ticket_data?.title || fp?.title || `${dept} issue detected in uploaded photo (${imgFlowFileState.filename})`;
      document.getElementById("imgFormTitle").value = suggestedTitle;
    }
    if (!existingDesc) {
      const detSummary = dets.length ? `Detected faults: ${dets.map(d => `${d.label} (${Math.round(d.confidence * 100)}%)`).join(", ")}. ` : "";
      const suggestedDesc = res.ticket_data?.description || fp?.description || `${detSummary}Submitted via Image Complaint flow for ${dept} maintenance inspection.`;
      document.getElementById("imgFormDescription").value = suggestedDesc;
    }
    showToast(fp ? `Trained YOLO detected '${fp.fault_class}' — formal complaint auto-filled!` : "Photo analyzed! Review the AI-assisted fields & location, then dispatch.", "amber");
  } catch (err) {
    badge.textContent = "Manual Mode";
    body.innerHTML = `<span style="color: var(--text-muted);">Vision analysis unavailable; your photo is still validated and attached for manual submission.</span>`;
  }
}

async function handleImageTicketSubmit(e) {
  e.preventDefault();
  const title = document.getElementById("imgFormTitle").value.trim();
  const description = document.getElementById("imgFormDescription").value.trim();
  const category = document.getElementById("imgFormCategory").value;
  const people_affected = document.getElementById("imgFormPeople").value;
  const loc = computeFormLocationPayload("img");

  let valid = true;
  if (!imgFlowFileState || !imgFlowFileState.dataUrl) {
    showFieldError("imgFlowFileErr", "Please attach a fault photo before submitting an Image Complaint.");
    valid = false;
  }
  if (title.length < 4) { showFieldError("imgTitleErr"); valid = false; }
  if (description.length < 6) { showFieldError("imgDescErr"); valid = false; }
  if (!loc.valid) { showFieldError("imgLocErr"); valid = false; }
  if (!valid) {
    showToast("Please attach an image and complete the highlighted fields.", "error");
    return;
  }

  const btn = document.getElementById("imgSubmitBtn");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-inline"></span> Uploading & Dispatching...`;

  try {
    const res = await api("/api/tickets", {
      method: "POST",
      body: JSON.stringify({
        title,
        description,
        category,
        people_affected,
        submission_mode: "image",
        photo_url: imgFlowFileState.dataUrl,
        ...loc
      })
    });

    if (res.ticket) {
      fireConfettiBurst();
      const locNote = res.ticket.is_custom_location ? "Custom Override" : "Saved Default";
      showToast(`Image Complaint ${res.ticket.ticket_code} submitted (${locNote})!`, "teal");
      resetImageForm();
      switchTab("complaints");
      await loadTickets();
    } else {
      showToast(res.error || "Failed to submit image complaint.", "error");
    }
  } catch (err) {
    showToast("Network error submitting image complaint.", "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "📷 Dispatch Image Complaint";
  }
}

function resetImageForm() {
  document.getElementById("imageTicketForm").reset();
  clearImgFlowPhoto();
  ["imgFlowFileErr", "imgTitleErr", "imgDescErr", "imgLocErr"].forEach(clearFieldError);
  applyDefaultLocationToForm("img");
}

// ============================================================================
// DEDICATED AI WORKSPACE (DRAFT, DUPLICATES, IMAGE CLASSIFIER + CS325 INSPECTOR)
// ============================================================================
async function runAiWorkspaceDraft() {
  const text = document.getElementById("aiDraftInput").value.trim();
  if (text.length < 4) {
    showToast("Enter a brief prompt describing your issue first.", "error");
    return;
  }
  const box = document.getElementById("aiDraftResultBox");
  box.style.display = "block";
  document.getElementById("aiDraftTitleOut").textContent = "Understanding prompt & writing formal complaint...";
  document.getElementById("aiDraftDescOut").textContent = "";

  const res = await api("/api/ai/draft", {
    method: "POST",
    body: JSON.stringify({ prompt: text })
  });

  if (res.draft) {
    renderAiDraftResult(res);
    showToast("Formal complaint & description written automatically!", "teal");
  } else {
    showToast(res.error || "Could not draft complaint", "error");
  }
}

function renderAiDraftResult(res) {
  lastAiDraft = res.draft;
  const d = res.draft;
  document.getElementById("aiDraftResultBox").style.display = "block";
  document.getElementById("aiDraftTitleOut").textContent = d.title;
  document.getElementById("aiDraftDescOut").textContent = d.description;
  document.getElementById("aiDraftDeptOut").textContent = d.department;
  const prioEl = document.getElementById("aiDraftPrioOut");
  prioEl.textContent = `${d.priority} (${d.priority_score}/100 • ${d.sla_hours}h SLA)`;
  prioEl.className = `badge badge-${d.priority.toLowerCase()}`;
  document.getElementById("aiDraftConfOut").textContent = `${Math.round((res.routing?.confidence || 0.85) * 100)}% conf`;
  const locEl = document.getElementById("aiDraftLocationOut");
  if (locEl) {
    const srcLabel = d.location_source === "prompt_extracted" ? "Extracted from Prompt (Override)" : "Auto-Filled from Profile Default";
    locEl.textContent = `📍 ${d.location_details} • ${d.category} • ${srcLabel}`;
  }
  renderDuplicateResults(res.duplicates || []);
}

async function runAiOnePromptAutoSubmit() {
  const text = document.getElementById("aiDraftInput").value.trim();
  if (text.length < 4) {
    showToast("Just type a short prompt describing your complaint first!", "error");
    return;
  }
  const btn = document.getElementById("aiAutoSubmitBtn");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner-inline"></span> Writing & Submitting...`;

  try {
    const res = await api("/api/ai/prompt-submit", {
      method: "POST",
      body: JSON.stringify({ prompt: text })
    });
    if (res.ticket) {
      renderAiDraftResult(res);
      fireConfettiBurst();
      showToast(`Formal ticket ${res.ticket.ticket_code} written & dispatched automatically!`, "teal");
      const actionsRow = document.getElementById("aiDraftActionsRow");
      if (actionsRow) {
        actionsRow.innerHTML = `
          <span class="badge status-Assigned">✅ Submitted: ${escapeHtml(res.ticket.ticket_code)}</span>
          <button type="button" class="btn btn-primary btn-sm" onclick="openTicketModal(${res.ticket.id})">🔍 Inspect Submitted Ticket</button>
          <button type="button" class="btn btn-secondary btn-sm" onclick="document.getElementById('aiDraftInput').value=''; document.getElementById('aiDraftResultBox').style.display='none';">New Prompt</button>
        `;
      }
      await loadTickets();
    } else {
      showToast(res.error || "Could not auto-submit complaint", "error");
    }
  } catch (err) {
    showToast("Network error during auto-submit", "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "⚡ Auto-Write & Submit Complaint";
  }
}

async function submitLastAiDraftDirectly() {
  if (!lastAiDraft) return;
  const d = lastAiDraft;
  const res = await api("/api/tickets", {
    method: "POST",
    body: JSON.stringify({
      title: d.title,
      description: d.description,
      category: d.category,
      department: d.department,
      priority: d.priority,
      people_affected: d.people_affected || "1",
      location_scope: d.location_scope,
      location_type: d.location_type,
      location_details: d.location_details,
      target_hostel: d.target_hostel,
      target_room_number: d.target_room_number,
      target_faculty_building: d.target_faculty_building,
      target_office_number: d.target_office_number,
      submission_mode: "standard"
    })
  });
  if (res.ticket) {
    fireConfettiBurst();
    showToast(`Dispatched ${res.ticket.ticket_code} automatically!`, "teal");
    await loadTickets();
    openTicketModal(res.ticket.id);
  } else {
    showToast(res.error || "Submission failed", "error");
  }
}

async function runAiWorkspaceDuplicates() {
  const text = document.getElementById("aiDraftInput").value.trim();
  if (!text) {
    showToast("Enter complaint text to check duplicates.", "error");
    return;
  }
  const res = await api("/api/ai/duplicates", {
    method: "POST",
    body: JSON.stringify({ text, location: getFormattedDefaultLocation(currentUser) })
  });
  renderDuplicateResults(res.potential_duplicates || []);
  showToast(`Scanned ${res.scanned_tickets || 0} tickets for duplicates.`, "teal");
}

function renderDuplicateResults(matches) {
  const container = document.getElementById("aiDuplicatesContainer");
  if (!container) return;
  if (!matches || matches.length === 0) {
    container.innerHTML = `<div style="font-size:0.8rem; color:var(--teal); font-weight:700;">✅ No similar duplicate tickets found in SQLite.</div>`;
    return;
  }
  container.innerHTML = `
    <div style="font-size:0.78rem; font-weight:800; color:var(--amber); margin-bottom:0.45rem;">⚠️ Potential Similar Tickets (${matches.length})</div>
    ${matches.map(m => `
      <div class="duplicate-card">
        <div>
          <div style="font-weight:750; font-size:0.84rem;">
            <span class="ticket-code">${escapeHtml(m.ticket_code)}</span> ${escapeHtml(m.title)}
          </div>
          <div style="font-size:0.75rem; color:var(--text-dim);">
            📍 ${escapeHtml(m.location_details)} • ${escapeHtml(m.department)} • ${escapeHtml(m.status)}
          </div>
        </div>
        <div style="display:flex; align-items:center; gap:0.45rem;">
          <span class="badge badge-high">${m.similarity_percent}% match</span>
        </div>
      </div>
    `).join("")}
  `;
}

function applyDraftToComplaint() {
  if (!lastAiDraft) return;
  const d = lastAiDraft;
  switchTab("submit");
  document.getElementById("formTitle").value = d.title || "";
  document.getElementById("formDescription").value = d.description || "";
  if (d.category) {
    ensureSelectOption("formCategory", d.category);
    document.getElementById("formCategory").value = d.category;
  }
  if (d.people_affected) {
    document.getElementById("formPeopleAffected").value = d.people_affected;
  }
  if (d.location_scope === "faculty" && d.target_faculty_building) {
    setFormLocationScope("std", "faculty");
    ensureSelectOption("stdFacultyBuilding", d.target_faculty_building);
    document.getElementById("stdFacultyBuilding").value = d.target_faculty_building;
    if (d.target_office_number) document.getElementById("stdOffice").value = d.target_office_number;
  } else if (d.location_scope === "hostel" && d.target_hostel) {
    setFormLocationScope("std", "hostel");
    ensureSelectOption("stdHostel", d.target_hostel);
    document.getElementById("stdHostel").value = d.target_hostel;
    if (d.target_room_number) document.getElementById("stdRoom").value = d.target_room_number;
  }
  evaluateOverrideState("std");
  triggerAIPrediction();
  showToast("Formal AI complaint applied to Standard Form!", "teal");
}

function handleAiWorkspaceImage(input) {
  if (input.files && input.files[0]) processAiWorkspaceImageFile(input.files[0]);
}

function processAiWorkspaceImageFile(file) {
  if (!file.type.startsWith("image/")) {
    showToast("Please select an image file.", "error");
    return;
  }
  const reader = new FileReader();
  reader.onload = async (e) => {
    const dataUrl = e.target.result;
    document.getElementById("aiImgResultBox").style.display = "block";
    document.getElementById("aiImgThumb").src = dataUrl;
    document.getElementById("aiImgSummaryText").textContent = "Running YOLO → VisionTriageSubAgent...";

    const res = await api("/api/vision/analyze", {
      method: "POST",
      body: JSON.stringify({ image_data: dataUrl, image_filename: file.name, message: "Classify this campus maintenance photo." })
    });
    lastAiWorkspaceVision = { dataUrl, filename: file.name, sizeBytes: file.size, result: res };

    const dept = res.routing?.department || "Electrical";
    const prio = res.prioritization?.priority || "Medium";
    const conf = Math.round((res.routing?.confidence || 0.85) * 100);
    document.getElementById("aiImgDeptBadge").textContent = dept;
    const pEl = document.getElementById("aiImgPrioBadge");
    pEl.textContent = prio;
    pEl.className = `badge badge-${prio.toLowerCase()}`;
    document.getElementById("aiImgConfBadge").textContent = `${conf}% conf`;
    document.getElementById("aiImgSummaryText").textContent = (res.reply || res.vision?.summary || "Analysis complete.").slice(0, 220);

    const dets = (res.vision && res.vision.detections) || [];
    document.getElementById("aiImgDetectionsOut").innerHTML = dets.length
      ? dets.slice(0, 6).map(d => `<span class="detection-chip">${escapeHtml(d.label)} ${Math.round(d.confidence * 100)}%</span>`).join("")
      : `<span style="font-size:0.78rem; color:var(--text-dim);">${escapeHtml(res.vision?.summary || "No YOLO bounding boxes")}</span>`;
    showToast("Image classified in AI Workspace!", "amber");
  };
  reader.readAsDataURL(file);
}

function applyVisionResultToImageComplaint() {
  if (!lastAiWorkspaceVision) return;
  const { dataUrl, filename, sizeBytes, result } = lastAiWorkspaceVision;
  imgFlowFileState = { dataUrl, filename, sizeBytes: sizeBytes || 0, width: 0, height: 0 };
  switchTab("submit-image");
  renderImgFlowPreview();
  const dept = result.routing?.department || "Electrical";
  const deptToCat = { Electrical: "Electrical", Plumbing: "Plumbing", IT: "IT & Network", Hostel: "Hostel & Furniture" };
  if (deptToCat[dept]) document.getElementById("imgFormCategory").value = deptToCat[dept];
  document.getElementById("imgFormTitle").value = result.ticket_data?.title || `${dept} fault detected in ${filename}`;
  document.getElementById("imgFormDescription").value = result.ticket_data?.description || (result.reply || "").slice(0, 300);
  showToast("Image & AI classification transferred to Image Complaint flow!", "teal");
}

// ============================================================================
// DEDICATED STATS SECTION (REAL SQLITE AGGREGATIONS)
// ============================================================================
function setStatsRange(rangeKey, btnEl) {
  activeStatsRange = rangeKey;
  document.querySelectorAll("#statsRangePills .range-pill").forEach(b => b.classList.remove("active"));
  if (btnEl) btnEl.classList.add("active");
  loadStats();
}

async function loadStats() {
  try {
    const data = await api(`/api/stats?range=${encodeURIComponent(activeStatsRange)}`);
    if (!data || data.error) return;

    const total = data.total_tickets || 0;
    const denom = Math.max(1, total);

    document.getElementById("metricTotalTickets").textContent = total;
    document.getElementById("metricCriticalCount").textContent = (data.priority_distribution && data.priority_distribution.Critical) || 0;
    document.getElementById("metricResolutionRate").textContent = `${data.resolution_rate_percent || 0}%`;
    document.getElementById("metricOverrideRate").textContent = `${data.location_override_stats?.override_rate_percent || 0}%`;
    document.getElementById("metricChatDeflection").textContent = `${data.chatbot_stats?.deflection_rate_percent || 0}%`;
    document.getElementById("metricAvgRating").textContent = `⭐ ${data.average_rating || 5.0} (${data.total_reviews || 0})`;

    // Status bars
    const statusColors = {
      Submitted: "#64748b", Assigned: "#0284c7", "In Progress": "#d97706",
      Resolved: "#0d9488", Closed: "#16a34a", Reopened: "#dc2626"
    };
    document.getElementById("statusBarsContainer").innerHTML =
      ["Submitted", "Assigned", "In Progress", "Resolved", "Closed", "Reopened"].map(st => {
        const count = (data.status_distribution && data.status_distribution[st]) || 0;
        const pct = Math.round((count / denom) * 100);
        return renderBarRow(st, count, pct, statusColors[st]);
      }).join("");

    // Department bars + Category chips
    document.getElementById("deptBarsContainer").innerHTML =
      ["IT", "Electrical", "Plumbing", "Hostel"].map(d => {
        const count = (data.department_distribution && data.department_distribution[d]) || 0;
        const pct = Math.round((count / denom) * 100);
        return renderBarRow(d, count, pct, "var(--primary)");
      }).join("");

    const cats = Object.entries(data.category_distribution || {});
    document.getElementById("categoryChipsContainer").innerHTML = cats.length
      ? cats.map(([c, n]) => `<span class="badge badge-low" style="text-transform:none;">${escapeHtml(c)}: ${n}</span>`).join("")
      : `<span style="font-size:0.78rem; color:var(--text-dim);">No categories in selected window</span>`;

    // Priority bars
    const prioColors = { Critical: "#dc2626", High: "#d97706", Medium: "#0284c7", Low: "#64748b" };
    document.getElementById("prioBarsContainer").innerHTML =
      ["Critical", "High", "Medium", "Low"].map(p => {
        const count = (data.priority_distribution && data.priority_distribution[p]) || 0;
        const pct = Math.round((count / denom) * 100);
        return renderBarRow(p, count, pct, prioColors[p]);
      }).join("");

    // Hostel vs Faculty Building
    const hCount = data.location_scope_distribution?.hostel || 0;
    const fCount = data.location_scope_distribution?.faculty || 0;
    const scopeDenom = Math.max(1, hCount + fCount);
    const hPct = Math.round((hCount / scopeDenom) * 100);
    const fPct = 100 - hPct;
    document.getElementById("scopeSegmentedBar").innerHTML = `
      <div style="width:${hPct}%; background:var(--teal);" title="Hostels: ${hCount}"></div>
      <div style="width:${fPct}%; background:var(--primary);" title="Faculty/Admin: ${fCount}"></div>
    `;
    document.getElementById("scopeSummaryRow").innerHTML = `
      <span style="color:var(--teal);">🏠 Hostels: ${hCount} (${hPct}%)</span>
      <span style="color:var(--primary);">🏛️ Faculty/Admin: ${fCount} (${fPct}%)</span>
    `;
    document.getElementById("topHostelsList").innerHTML = (data.hostel_breakdown || []).length
      ? data.hostel_breakdown.map(x => `<div style="display:flex; justify-content:space-between;"><span>${escapeHtml(x.name)}</span><strong>${x.count}</strong></div>`).join("")
      : `<span style="color:var(--text-dim);">No hostel records</span>`;
    document.getElementById("topFacultyList").innerHTML = (data.faculty_breakdown || []).length
      ? data.faculty_breakdown.map(x => `<div style="display:flex; justify-content:space-between; gap:0.5rem;"><span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtml(x.name)}</span><strong>${x.count}</strong></div>`).join("")
      : `<span style="color:var(--text-dim);">No faculty records</span>`;

    // Saved Default vs Custom Override
    const defCount = data.location_override_stats?.saved_default || 0;
    const ovCount = data.location_override_stats?.custom_override || 0;
    const ovDenom = Math.max(1, defCount + ovCount);
    const defPct = Math.round((defCount / ovDenom) * 100);
    const ovPct = 100 - defPct;
    document.getElementById("overrideSegmentedBar").innerHTML = `
      <div style="width:${defPct}%; background:var(--teal);" title="Saved Default: ${defCount}"></div>
      <div style="width:${ovPct}%; background:var(--amber);" title="Custom Override: ${ovCount}"></div>
    `;
    document.getElementById("overrideSummaryRow").innerHTML = `
      <span style="color:var(--teal);">✓ Saved Default: ${defCount} (${defPct}%)</span>
      <span style="color:var(--amber);">📍 Custom Override: ${ovCount} (${ovPct}%)</span>
    `;
    const byRole = Object.entries(data.location_override_stats?.by_role || {});
    document.getElementById("overrideByRoleContainer").innerHTML = byRole.length
      ? byRole.map(([role, stats]) => `
        <div class="glass-inset" style="display:flex; justify-content:space-between; align-items:center; padding:0.48rem 0.75rem;">
          <strong>${escapeHtml(role)}</strong>
          <span>
            <span style="color:var(--teal); font-weight:700;">${stats.saved_default} default</span> ·
            <span style="color:var(--amber); font-weight:700;">${stats.custom_override} override</span>
          </span>
        </div>
      `).join("")
      : "";

    const stdMode = data.submission_mode_distribution?.standard || 0;
    const imgMode = data.submission_mode_distribution?.image || 0;
    document.getElementById("submissionModeRow").innerHTML = `
      <span>📝 Standard Form: <strong>${stdMode}</strong></span>
      <span>📷 Image Complaints: <strong>${imgMode}</strong></span>
    `;

    // Daily Trend Chart
    const trends = data.daily_trends || [];
    const maxVal = Math.max(1, ...trends.map(t => Math.max(t.submitted, t.resolved)));
    document.getElementById("trendsChartContainer").innerHTML = trends.length
      ? trends.map(t => {
        const subH = Math.max(6, Math.round((t.submitted / maxVal) * 108));
        const resH = Math.max(4, Math.round((t.resolved / maxVal) * 108));
        return `
          <div class="trend-col" title="${t.date}: ${t.submitted} submitted, ${t.resolved} resolved">
            <div style="font-size:0.68rem; color:var(--text-dim); font-weight:700;">${t.submitted}/${t.resolved}</div>
            <div class="trend-bars">
              <div class="trend-bar" style="height:${subH}px; background:var(--primary);"></div>
              <div class="trend-bar" style="height:${resH}px; background:var(--teal);"></div>
            </div>
            <div class="trend-label">${escapeHtml(t.date.slice(5))}</div>
          </div>
        `;
      }).join("")
      : `<div style="margin:auto; color:var(--text-dim); font-size:0.85rem;">No complaints recorded in this time window.</div>`;
  } catch (e) {
    showToast("Failed to load stats.", "error");
  }
}

function renderBarRow(label, count, pct, color) {
  return `
    <div>
      <div style="display:flex; justify-content:space-between; font-size:0.84rem; margin-bottom:3px;">
        <span style="font-weight:700;">${escapeHtml(label)}</span>
        <span style="font-weight:750; color:var(--text-muted);">${count} (${pct}%)</span>
      </div>
      <div style="background:var(--bg-subtle); height:8px; border-radius:9999px; overflow:hidden;">
        <div style="width:${pct}%; background:${color}; height:100%; transition:width 0.45s ease;"></div>
      </div>
    </div>
  `;
}

async function runLiveBenchmark() {
  const badge = document.getElementById("benchmarkAccuracyBadge");
  badge.textContent = "Running...";
  try {
    const data = await api("/api/ai/benchmark");
    badge.textContent = data.accuracy_percent;
    fireConfettiBurst();
    showToast(`210-Complaint Benchmark: ${data.accuracy_percent} accuracy!`, "teal");
  } catch (e) {
    badge.textContent = "Error";
  }
}

// ============================================================================
// DEDICATED TEST / QA CONSOLE
// ============================================================================
async function runHealthCheck() {
  const badge = document.getElementById("healthStatusBadge");
  const out = document.getElementById("healthOutputPre");
  const grid = document.getElementById("healthMetricsGrid");
  badge.textContent = "Checking...";
  const t0 = performance.now();
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const totalMs = Math.round(performance.now() - t0);
    badge.textContent = data.status === "healthy" ? `HEALTHY (${totalMs} ms)` : "DEGRADED";
    badge.className = data.status === "healthy" ? "badge status-Resolved" : "badge badge-critical";
    if (grid && data.db) {
      grid.innerHTML = `
        <div class="glass-inset" style="padding:0.6rem 0.78rem;">
          <div style="font-size:0.7rem; color:var(--text-dim);">DB Latency</div>
          <strong>${data.db.latency_ms} ms</strong>
        </div>
        <div class="glass-inset" style="padding:0.6rem 0.78rem;">
          <div style="font-size:0.7rem; color:var(--text-dim);">Schema Migrated</div>
          <strong>${data.db.schema_migrated ? "✅ Verified" : "❌ Missing cols"}</strong>
        </div>
        <div class="glass-inset" style="padding:0.6rem 0.78rem;">
          <div style="font-size:0.7rem; color:var(--text-dim);">Users / Tickets</div>
          <strong>${data.db.row_counts?.users ?? 0} / ${data.db.row_counts?.tickets ?? 0}</strong>
        </div>
        <div class="glass-inset" style="padding:0.6rem 0.78rem;">
          <div style="font-size:0.7rem; color:var(--text-dim);">NLP / Vision</div>
          <strong>${data.ai?.nlp_router_trained ? "Trained" : "Idle"} / ${escapeHtml(data.ai?.vision?.status || "ready")}</strong>
        </div>
      `;
    }
    out.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    badge.textContent = "UNREACHABLE";
    badge.className = "badge badge-critical";
    out.textContent = String(e);
  }
}

async function generateQaSample(scenario) {
  const out = document.getElementById("qaSampleOutputPre");
  const banner = document.getElementById("qaSampleResultBanner");
  out.textContent = `Generating sample complaint '${scenario}'...`;
  const data = await api("/api/test/generate-sample", {
    method: "POST",
    body: JSON.stringify({ scenario })
  });
  out.textContent = JSON.stringify(data, null, 2);
  if (data.ticket) {
    const t = data.ticket;
    banner.style.display = "flex";
    banner.style.gap = "0.5rem";
    banner.style.alignItems = "center";
    banner.style.flexWrap = "wrap";
    banner.innerHTML = `
      <span class="badge status-Assigned">${escapeHtml(t.ticket_code)}</span>
      <span class="badge ${t.is_custom_location ? "badge-override-loc" : "badge-default-loc"}">
        ${t.is_custom_location ? "📍 Custom Override" : "✓ Saved Default"}
      </span>
      <span class="badge badge-image-mode">${escapeHtml(t.submission_mode)}</span>
      <button type="button" class="btn btn-primary btn-sm" onclick="openTicketModal(${t.id})">Inspect Drawer</button>
    `;
    showToast(`Created sample ${t.ticket_code} (${scenario})`, "teal");
    await loadTickets();
  } else {
    showToast(data.error || "Failed to generate sample", "error");
  }
}

function loadQaEndpointTemplate() {
  const sel = document.getElementById("qaEndpointSelect");
  const ta = document.getElementById("qaPayloadTextarea");
  if (!sel || !ta) return;
  const tpl = QA_ENDPOINT_TEMPLATES[sel.value];
  ta.value = tpl ? JSON.stringify(tpl, null, 2) : "// GET request — no JSON body needed";
  ta.disabled = !tpl;
}

async function runQaEndpointInspector() {
  const selVal = document.getElementById("qaEndpointSelect").value;
  const [method, path] = selVal.split(" ");
  const ta = document.getElementById("qaPayloadTextarea");
  const out = document.getElementById("qaInspectorOutputPre");
  const badge = document.getElementById("qaLatencyBadge");

  let bodyStr = undefined;
  if (method !== "GET") {
    try {
      JSON.parse(ta.value);
      bodyStr = ta.value;
    } catch (e) {
      showToast("Invalid JSON payload in inspector.", "error");
      return;
    }
  }

  out.textContent = `Calling ${method} ${path}...`;
  const t0 = performance.now();
  try {
    const headers = { "Content-Type": "application/json" };
    if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
    const res = await fetch(path, { method, headers, body: bodyStr });
    const json = await res.json().catch(() => ({}));
    const ms = Math.round(performance.now() - t0);
    badge.textContent = `HTTP ${res.status} • ${ms} ms`;
    out.textContent = JSON.stringify(json, null, 2);
  } catch (err) {
    badge.textContent = "ERR";
    out.textContent = String(err);
  }
}

function renderInitialChecklist() {
  const container = document.getElementById("qaChecklistContainer");
  if (!container || container.children.length > 0) return;
  const checks = [
    "Authenticated user profile exposes default location metadata",
    "Standard Complaint form auto-fills from DB profile",
    "Image Complaint form auto-fills from DB profile",
    "Editing target building/room triggers Custom Override flag",
    "Reset-to-Saved-Default restores DB profile defaults cleanly"
  ];
  container.innerHTML = checks.map(c => `
    <div class="checklist-item">
      <span>${escapeHtml(c)}</span>
      <span class="badge badge-low">Pending</span>
    </div>
  `).join("");
}

async function runAutoFillVerificationChecklist() {
  const container = document.getElementById("qaChecklistContainer");
  const results = [];

  // 1. Fresh DB profile check
  const me = await api("/api/auth/me");
  const u = me.user;
  const hasLocMeta = Boolean(u && (
    (u.role === "Student" && u.hostel && u.room_number) ||
    (u.role !== "Student" && u.faculty_building && u.office_number) ||
    (u.default_location && typeof u.default_location.scope === "string")
  ));
  results.push({
    label: `DB Profile exposes default location (${u?.role}: ${getFormattedDefaultLocation(u)})`,
    pass: hasLocMeta
  });

  // 2. Standard form auto-fill
  applyDefaultLocationToForm("std");
  const stdLoc = computeFormLocationPayload("std");
  results.push({
    label: `Standard Form auto-filled (${stdLoc.location_details || "empty"}) with is_custom=false`,
    pass: stdLoc.valid && !stdLoc.is_custom_location
  });

  // 3. Image form auto-fill
  applyDefaultLocationToForm("img");
  const imgLoc = computeFormLocationPayload("img");
  results.push({
    label: `Image Form auto-filled (${imgLoc.location_details || "empty"}) with is_custom=false`,
    pass: imgLoc.valid && !imgLoc.is_custom_location
  });

  // 4. Cross-building override test
  const altScope = formScopes.std === "hostel" ? "faculty" : "hostel";
  setFormLocationScope("std", altScope);
  if (altScope === "faculty") {
    document.getElementById("stdOffice").value = "QA-999";
  } else {
    document.getElementById("stdRoom").value = "QA-999";
  }
  evaluateOverrideState("std");
  const overriddenNow = isLocationOverridden("std");
  results.push({
    label: "Switching scope/room marks form as Custom Override (is_custom=true)",
    pass: overriddenNow
  });

  // 5. Reset to saved default
  applyDefaultLocationToForm("std");
  const restored = !isLocationOverridden("std");
  results.push({
    label: "Reset to Saved Default restores DB profile values & clears override",
    pass: restored
  });

  container.innerHTML = results.map(r => `
    <div class="checklist-item ${r.pass ? "pass" : "fail"}">
      <span>${escapeHtml(r.label)}</span>
      <span class="badge ${r.pass ? "status-Resolved" : "badge-critical"}">${r.pass ? "PASS" : "FAIL"}</span>
    </div>
  `).join("");

  const allPass = results.every(r => r.pass);
  showToast(allPass ? "All 5 auto-fill & override verification checks passed!" : "Some QA checks need attention.", allPass ? "teal" : "error");
}

// ============================================================================
// SLIDE-OVER TICKET DETAIL DRAWER, LIFECYCLE & FEEDBACK
// ============================================================================
async function openTicketModal(ticketId) {
  activeTicketId = ticketId;
  const drawer = document.getElementById("ticketDrawer");

  try {
    const data = await api(`/api/tickets/${ticketId}`);
    if (!data.ticket) return;
    const t = data.ticket;
    const history = data.history || [];

    document.getElementById("modalTicketCode").textContent = t.ticket_code;
    document.getElementById("modalTicketTitle").textContent = t.title;
    document.getElementById("modalTicketDesc").textContent = t.description;
    document.getElementById("modalTicketLoc").textContent = t.location_details;
    document.getElementById("modalTicketCategory").textContent = `${t.category || "Maintenance"} • ${t.location_type || ""}`;
    document.getElementById("modalTicketReporter").textContent = `${t.reporter_name} (${t.reporter_role} • ID #${t.reported_by_id})`;

    const prioBadge = document.getElementById("modalPriorityBadge");
    prioBadge.textContent = `${t.priority} (${t.priority_score}/100)`;
    prioBadge.className = `badge badge-${t.priority.toLowerCase()}`;

    const statusBadge = document.getElementById("modalStatusBadge");
    statusBadge.textContent = t.status;
    statusBadge.className = `badge status-${t.status.replace(/\s+/g, "")}`;

    document.getElementById("modalDeptBadge").textContent = t.department;

    const locBadge = document.getElementById("modalLocSourceBadge");
    if (t.is_custom_location) {
      locBadge.className = "badge badge-override-loc";
      locBadge.textContent = "📍 Custom Override";
    } else {
      locBadge.className = "badge badge-default-loc";
      locBadge.textContent = "✓ Saved Default";
    }

    const modeBadge = document.getElementById("modalModeBadge");
    modeBadge.style.display = (t.submission_mode === "image" || t.photo_url) ? "inline-flex" : "none";

    const photoBox = document.getElementById("modalPhotoBox");
    if (t.photo_url) {
      document.getElementById("modalPhotoImg").src = t.photo_url;
      photoBox.style.display = "block";
    } else {
      photoBox.style.display = "none";
    }

    const workerBox = document.getElementById("modalAssignedWorkerBox");
    if (t.assigned_worker_name) {
      workerBox.style.display = "block";
      document.getElementById("modalAssignedWorkerName").textContent = `${t.assigned_worker_name} (${t.department} Team)`;
    } else {
      workerBox.style.display = "none";
    }

    document.getElementById("modalAuditTimeline").innerHTML = history.map(h => `
      <div class="timeline-item">
        <div class="timeline-dot"></div>
        <div style="font-size: 0.86rem; font-weight: 800; color: var(--primary);">
          ${escapeHtml(h.action)} ${h.new_status ? `→ ${escapeHtml(h.new_status)}` : ""}
        </div>
        <div style="font-size: 0.79rem; color: var(--text-muted); margin-top: 2px;">
          By <strong>${escapeHtml(h.actor_name)}</strong> • ${formatDate(h.timestamp)}
        </div>
        <div style="font-size: 0.79rem; color: var(--text-dim); margin-top: 3px;">
          ${escapeHtml(h.remarks || "")}
        </div>
      </div>
    `).join("");

    const actionsBar = document.getElementById("modalActionsBar");
    let actionButtons = "";
    const isReporter = currentUser && currentUser.id === t.reported_by_id;
    const isWorker = currentUser && currentUser.role === "Worker";
    const isAdmin = currentUser && currentUser.role === "Admin";

    if (t.status === "Assigned" && (isWorker || isAdmin)) {
      actionButtons += `<button class="btn btn-primary btn-sm" onclick="changeStatus(${t.id}, 'In Progress')">▶ Start Work</button>`;
    }
    if (t.status === "In Progress" && (isWorker || isAdmin)) {
      actionButtons += `<button class="btn btn-tomato btn-sm" onclick="promptResolveTicket(${t.id})">✔ Mark Resolved</button>`;
    }
    if (t.status === "Resolved" && (isReporter || isAdmin)) {
      actionButtons += `<button class="btn btn-tomato btn-sm" onclick="openFeedbackModal(${t.id})">⭐ Rate & Close</button>`;
      actionButtons += `<button class="btn btn-secondary btn-sm" onclick="promptReopenTicket(${t.id})">🔄 Reopen</button>`;
    }
    if (t.status === "Closed" && (isReporter || isAdmin)) {
      actionButtons += `<button class="btn btn-secondary btn-sm" onclick="promptReopenTicket(${t.id})">🔄 Reopen Ticket</button>`;
    }

    actionsBar.innerHTML = actionButtons || `<span style="font-size: 0.82rem; color: var(--text-dim);">No pending lifecycle actions for your role.</span>`;
    drawer.classList.add("open");
  } catch (e) {
    showToast("Could not load ticket details", "error");
  }
}

function closeTicketModal() {
  const drawer = document.getElementById("ticketDrawer");
  if (drawer) drawer.classList.remove("open");
}

function closeModal(e) {
  if (e.target.classList.contains("modal-overlay")) e.target.style.display = "none";
}

async function changeStatus(ticketId, newStatus, notes = "") {
  try {
    const res = await api(`/api/tickets/${ticketId}/status`, {
      method: "POST",
      body: JSON.stringify({ status: newStatus, notes })
    });
    showToast(res.message || `Status updated to ${newStatus}`, "teal");
    closeTicketModal();
    await loadTickets();
  } catch (e) {
    showToast("Failed to update status", "error");
  }
}

function promptResolveTicket(ticketId) {
  const notes = prompt("Enter technician repair notes / components replaced:", "Fixed fault and verified normal operation.");
  if (notes !== null) changeStatus(ticketId, "Resolved", notes);
}

function promptReopenTicket(ticketId) {
  const reason = prompt("State the reason for reopening this complaint:", "Problem reoccurred after technician left.");
  if (reason) changeStatus(ticketId, "Reopened", reason);
}

function openFeedbackModal(ticketId) {
  activeTicketId = ticketId;
  closeTicketModal();
  document.getElementById("feedbackModal").style.display = "flex";
}

function closeFeedbackModal() {
  document.getElementById("feedbackModal").style.display = "none";
}

function setRating(stars) {
  currentRating = stars;
  const ratingTexts = ["1 Star - Poor", "2 Stars - Fair", "3 Stars - Good", "4 Stars - Very Good", "5 Stars - Excellent!"];
  document.getElementById("ratingText").textContent = ratingTexts[stars - 1];
  document.querySelectorAll("#starRating span").forEach((s, idx) => {
    s.style.opacity = idx < stars ? "1.0" : "0.25";
  });
}

async function submitTicketFeedback() {
  const comment = document.getElementById("feedbackComment").value;
  try {
    const res = await api(`/api/tickets/${activeTicketId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ rating: currentRating, comments: comment })
    });
    fireConfettiBurst();
    showToast(res.message || "Feedback submitted! Ticket closed.", "teal");
    closeFeedbackModal();
    await loadTickets();
  } catch (e) {
    showToast("Failed to submit feedback", "error");
  }
}

function renderWorkerTickets() {
  const container = document.getElementById("workerTicketsContainer");
  if (!container) return;
  const workerTickets = allTickets.filter(t => t.status === "Assigned" || t.status === "In Progress" || t.status === "Submitted");
  if (workerTickets.length === 0) {
    container.innerHTML = `<div class="card" style="text-align: center; color: var(--text-muted); padding: 2.5rem;">No active work orders in queue.</div>`;
    return;
  }
  container.innerHTML = workerTickets.map(t => `
    <div class="card" style="margin-bottom: 1rem; border-left: 5px solid ${t.priority === "Critical" ? "var(--danger)" : "var(--primary)"};">
      <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 0.75rem;">
        <div>
          <span class="ticket-code">${escapeHtml(t.ticket_code)}</span>
          <span class="badge badge-${t.priority.toLowerCase()}" style="margin-left: 0.4rem;">${escapeHtml(t.priority)}</span>
          <span class="badge ${t.is_custom_location ? "badge-override-loc" : "badge-default-loc"}" style="margin-left: 0.35rem;">
            ${t.is_custom_location ? "📍 Override" : "✓ Default"}
          </span>
          <h3 style="font-size: 1.08rem; margin-top: 0.35rem;">${escapeHtml(t.title)}</h3>
          <p style="font-size: 0.86rem; color: var(--text-muted); margin: 0.4rem 0;">${escapeHtml(t.description)}</p>
          <div style="font-size: 0.8rem; color: var(--text-dim);">
            📍 ${escapeHtml(t.location_details)} • Reporter: ${escapeHtml(t.reporter_name)}
          </div>
        </div>
        <div style="display: flex; flex-direction: column; gap: 0.55rem; align-items: flex-end;">
          <span class="badge status-${t.status.replace(/\s+/g, "")}">${escapeHtml(t.status)}</span>
          <button class="btn btn-primary btn-sm" onclick="openTicketModal(${t.id})">Open Work Order</button>
        </div>
      </div>
    </div>
  `).join("");
}

// ============================================================================
// 24/7 AI CHATBOT CONCIERGE & CS325 INSPECTOR HELPERS
// ============================================================================
function toggleChatDrawer(forceOpen = null) {
  const drawer = document.getElementById("chatDrawer");
  if (forceOpen === true) drawer.classList.remove("hidden");
  else if (forceOpen === false) drawer.classList.add("hidden");
  else drawer.classList.toggle("hidden");
}

function stageChatImageFile(file) {
  const reader = new FileReader();
  reader.onload = (e) => {
    pendingChatImage = { dataUrl: e.target.result, filename: file.name };
    document.getElementById("chatPendingThumb").src = e.target.result;
    document.getElementById("chatPendingName").textContent = file.name;
    document.getElementById("chatPendingImage").style.display = "flex";
    showToast(`Attached ${file.name}. Send to trigger YOLO → ${activeModelLabel}!`, "amber");
  };
  reader.readAsDataURL(file);
}

function handleChatImageSelected(input) {
  if (input.files && input.files[0]) stageChatImageFile(input.files[0]);
}

function clearChatImage() {
  pendingChatImage = null;
  const panel = document.getElementById("chatPendingImage");
  if (panel) panel.style.display = "none";
  const input = document.getElementById("chatImageInput");
  if (input) input.value = "";
}

function renderVisionDetectionsHtml(vision) {
  if (!vision) return "";
  const dets = vision.detections || [];
  const inner = dets.length
    ? dets.slice(0, 6).map(d => `<span class="detection-chip">${escapeHtml(d.label)} ${Math.round(d.confidence * 100)}%</span>`).join("")
    : `<span style="color: var(--text-muted);">${escapeHtml(vision.summary || "No detections")}</span>`;
  return `
    <div class="detection-box">
      <div style="font-weight: 800; margin-bottom: 3px;">🎯 YOLO (${escapeHtml(vision.status || "unknown")} • ${escapeHtml(vision.backend || "none")})</div>
      ${inner}
    </div>
  `;
}

function renderAgentTraceHtml(trace) {
  if (!trace) return "";
  const pills = [];
  if (trace.subagent) pills.push(`subagent:${trace.subagent}`);
  if (trace.model) pills.push(`model:${trace.model}`);
  (trace.skills_used || []).forEach(s => pills.push(`skill:${s}`));
  (trace.tools_called || []).forEach(t => pills.push(`tool:${t}`));
  if (trace.rag_citations && trace.rag_citations.length) pills.push(`rag:${trace.rag_citations.length} citations`);
  if (typeof trace.yolo_detections_count === "number") pills.push(`yolo:${trace.yolo_detections_count} dets`);
  return `
    <details class="trace-details">
      <summary>🔍 Agent Trace (${pills.length} signals)</summary>
      <div style="margin-top: 4px;">${pills.map(p => `<span class="trace-pill">${escapeHtml(p)}</span>`).join("")}</div>
    </details>
  `;
}

async function sendChatMessage() {
  const input = document.getElementById("chatInput");
  const msg = input.value.trim();
  const imgObj = pendingChatImage;
  if (!msg && !imgObj) return;

  if (imgObj) {
    appendChatMsg("user", `<img class="chat-msg-img" src="${imgObj.dataUrl}" alt="${escapeHtml(imgObj.filename)}">${escapeHtml(msg || `Analyze attached image: ${imgObj.filename}`)}`, true);
  } else {
    appendChatMsg("user", msg);
  }
  chatHistory.push({ role: "user", text: msg || `[Image uploaded: ${imgObj.filename}]` });
  input.value = "";
  clearChatImage();

  const typingIndicator = showTypingIndicator();
  try {
    const payload = { message: msg, history: chatHistory };
    if (imgObj) {
      payload.image_data = imgObj.dataUrl;
      payload.image_filename = imgObj.filename;
    }
    const data = await api("/api/ai/chat", { method: "POST", body: JSON.stringify(payload) });
    typingIndicator.remove();
    chatHistory.push({ role: "model", text: data.reply || "" });

    let botContent = formatMarkdown(data.reply || "Processing...");
    if (data.vision) botContent += renderVisionDetectionsHtml(data.vision);
    if (data.ticket_data) {
      const safeJson = JSON.stringify(data.ticket_data).replace(/'/g, "&#39;");
      botContent += `
        <div style="margin-top: 0.75rem; display: flex; gap: 0.45rem; flex-wrap: wrap;">
          <button class="btn btn-tomato btn-sm" onclick='autoSubmitTicketFromChat(${safeJson})'>⚡ Auto-Submit Formal Ticket</button>
          <button class="btn btn-secondary btn-sm" onclick='prefillTicketFromChat(${safeJson})'>📝 Review in Form</button>
        </div>
      `;
    }
    if (data.trace) botContent += renderAgentTraceHtml(data.trace);
    appendChatMsg("bot", botContent, true);
  } catch (e) {
    typingIndicator.remove();
    appendChatMsg("bot", "Sorry, our maintenance concierge is reconnecting. Please try again.");
  }
}

function toggleGeminiSettings() {
  const panel = document.getElementById("geminiSettingsPanel");
  if (panel) panel.style.display = panel.style.display === "none" ? "block" : "none";
}

async function checkGeminiAgentStatus() {
  try {
    const res = await api("/api/ai/agent-status");
    const badge = document.getElementById("geminiKeyStatusBadge");
    const activeBadge = document.getElementById("activeModelBadge");
    const sub = document.getElementById("agentStatusSubtitle");
    const capModel = document.getElementById("capModelBadge");
    if (res.display_name) activeModelLabel = res.display_name;
    if (capModel && res.active_model) capModel.textContent = res.active_model;
    if (res.has_gemini_key) {
      if (badge) { badge.textContent = `Active (${res.masked_key})`; badge.className = "badge status-Resolved"; }
      if (activeBadge) activeBadge.textContent = activeModelLabel;
      if (sub) sub.textContent = `● Live ${activeModelLabel} Agent`;
    } else {
      if (badge) { badge.textContent = "Plug in API Key"; badge.className = "badge badge-low"; }
      if (activeBadge) activeBadge.textContent = activeModelLabel;
    }
  } catch (e) {}
}

async function saveGeminiKey() {
  const input = document.getElementById("geminiApiKeyInput");
  const key = input.value.trim();
  if (!key) { showToast("Please paste a valid Gemini API key", "error"); return; }
  const res = await api("/api/ai/set-key", { method: "POST", body: JSON.stringify({ api_key: key }) });
  if (res.message) {
    input.value = "";
    showToast(res.message, "teal");
    fireConfettiBurst();
    toggleGeminiSettings();
    await checkGeminiAgentStatus();
  }
}

async function demoRagQuery() {
  const q = document.getElementById("ragQueryInput").value.trim();
  const out = document.getElementById("ragDemoOutput");
  out.textContent = "Retrieving chunks...";
  const res = await api("/api/rag/query", { method: "POST", body: JSON.stringify({ query: q, top_k: 3 }) });
  out.textContent = JSON.stringify(res, null, 2);
  showToast(`RAG retrieved ${res.match_count || 0} cited chunks`, "teal");
}

async function demoListTools() {
  document.getElementById("toolsDemoOutput").textContent = JSON.stringify(await api("/api/tools"), null, 2);
}

async function demoCallTool(name, args) {
  const out = document.getElementById("toolsDemoOutput");
  out.textContent = `Calling tool '${name}'...`;
  const res = await api("/api/tools/call", { method: "POST", body: JSON.stringify({ name, arguments: args }) });
  out.textContent = JSON.stringify(res, null, 2);
  showToast(res.ok ? `Tool '${name}' executed` : `Tool '${name}' blocked/failed`, res.ok ? "teal" : "error");
}

async function demoMcpCall(method, params) {
  const out = document.getElementById("mcpDemoOutput");
  out.textContent = `Sending JSON-RPC ${method}...`;
  const res = await api("/api/mcp", { method: "POST", body: JSON.stringify({ jsonrpc: "2.0", id: Date.now(), method, params }) });
  out.textContent = JSON.stringify(res, null, 2);
  showToast(`MCP '${method}' responded`, "teal");
}

async function demoLoadSkills() {
  document.getElementById("skillsDemoOutput").textContent = JSON.stringify(await api("/api/skills"), null, 2);
}

async function demoRunSkill(name, input) {
  const out = document.getElementById("skillsDemoOutput");
  out.textContent = `Running skill '${name}'...`;
  const res = await api("/api/skills/run", { method: "POST", body: JSON.stringify({ name, input }) });
  out.textContent = JSON.stringify(res, null, 2);
}

async function demoLoadSubagents() {
  const out = document.getElementById("skillsDemoOutput");
  if (!out) return;
  out.textContent = JSON.stringify(await api("/api/ai/subagents"), null, 2);
}

async function demoVisionStatus() {
  document.getElementById("skillsDemoOutput").textContent = JSON.stringify(await api("/api/vision/status"), null, 2);
}

function showTypingIndicator() {
  const container = document.getElementById("chatMessages");
  const div = document.createElement("div");
  div.className = "chat-msg bot";
  div.innerHTML = `<div class="typing-indicator"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div>`;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return div;
}

function sendQuickChat(promptText) {
  document.getElementById("chatInput").value = promptText;
  sendChatMessage();
}

function appendChatMsg(sender, text, isHtml = false) {
  const container = document.getElementById("chatMessages");
  const div = document.createElement("div");
  div.className = `chat-msg ${sender}`;
  if (isHtml) div.innerHTML = text;
  else div.textContent = text;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

async function autoSubmitTicketFromChat(ticketData) {
  const loc = computeFormLocationPayload("std");
  const payload = {
    title: ticketData.title || "Formal Campus Maintenance Request",
    description: ticketData.description || "Submitted via GIKFix AI Concierge.",
    category: ticketData.category || "General Maintenance",
    department: ticketData.department,
    priority: ticketData.priority,
    people_affected: ticketData.people_affected || "1",
    location_scope: ticketData.location_scope || loc.location_scope,
    location_type: ticketData.location_type || loc.location_type,
    location_details: ticketData.location_details || loc.location_details,
    target_hostel: ticketData.target_hostel || loc.target_hostel,
    target_room_number: ticketData.target_room_number || loc.target_room_number,
    target_faculty_building: ticketData.target_faculty_building || loc.target_faculty_building,
    target_office_number: ticketData.target_office_number || loc.target_office_number,
    submission_mode: "standard"
  };
  const res = await api("/api/tickets", { method: "POST", body: JSON.stringify(payload) });
  if (res.ticket) {
    fireConfettiBurst();
    showToast(`Auto-submitted ${res.ticket.ticket_code} (${res.ticket.department} • ${res.ticket.priority})!`, "teal");
    appendChatMsg("bot", `✅ **Ticket ${escapeHtml(res.ticket.ticket_code)}** has been formally logged & routed to **${escapeHtml(res.ticket.department)}** (${escapeHtml(res.ticket.priority)} priority).`, true);
    await loadTickets();
  } else {
    showToast(res.error || "Could not auto-submit ticket.", "error");
  }
}

function prefillTicketFromChat(ticketData) {
  toggleChatDrawer(false);
  lastAiDraft = ticketData;
  applyDraftToComplaint();
}

// ============================================================================
// UTILITY HELPERS
// ============================================================================
function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function formatDate(isoStr) {
  if (!isoStr) return "";
  const d = new Date(isoStr);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function formatMarkdown(text) {
  if (!text) return "";
  return escapeHtml(text)
    .replace(/^### (.*$)/gim, '<h4 style="color: var(--primary); font-weight: 800; margin-bottom: 4px;">$1</h4>')
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    .replace(/\n/g, "<br>");
}
