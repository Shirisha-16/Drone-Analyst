const ZONES = {
  drone_dock: [160, 24],
  main_gate: [48, 70],
  parking: [120, 130],
  garage: [230, 120],
  loading_dock: [240, 200],
  perimeter_east: [290, 80],
};

const state = { mission: null, step: 0, timer: null };

async function boot() {
  const res = await fetch("/api/mission");
  state.mission = await res.json();
  renderKpis();
  document.getElementById("summary").textContent = state.mission.summary.sentence;
  drawYard(null);
  fillLogs();
  fillIndex(state.mission.frames);
  fillAlerts(state.mission.alerts);
  bind();
  play();
}

function renderKpis() {
  const s = state.mission.summary;
  document.getElementById("kpis").innerHTML = [
    ["Frames", s.frame_count],
    ["Objects", s.unique_objects.length],
    ["Alerts", s.alert_count],
    ["F150 visits", visits("f150")],
  ]
    .map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`)
    .join("");
}

function visits(needle) {
  const t = state.mission.tracks.find((x) => x.label.toLowerCase().includes(needle));
  return t ? t.visit_count : 0;
}

function drawYard(active) {
  const svg = document.getElementById("yard");
  const nodes = Object.entries(ZONES)
    .map(([name, [x, y]]) => {
      const on = name === active ? "on" : "";
      const drone = name === active ? `<circle class="drone" cx="${x}" cy="${y - 16}" r="4" />` : "";
      return `<rect class="zone ${on}" x="${x - 28}" y="${y - 12}" width="56" height="28" rx="6" />
        <text class="zlabel" x="${x}" y="${y + 4}" text-anchor="middle">${name.replace("_", " ")}</text>${drone}`;
    })
    .join("");
  svg.innerHTML = `<rect x="8" y="8" width="304" height="264" rx="12" fill="#0b1218" stroke="#223140" />
    <text x="16" y="268" fill="#5b7388" font-size="10">Simulated yard · not GIS</text>${nodes}`;
}

function showFrame(i) {
  const frames = state.mission.frames;
  const f = frames[i];
  if (!f) return;
  document.getElementById("clock").textContent = f.ts.slice(11, 16);
  document.getElementById("caption").textContent = f.caption.replace(/^Frame \d+:\s*/, "");
  document.getElementById("chips").innerHTML = f.detections
    .map((d) => `<li>${d.label} · ${d.track_id}</li>`)
    .join("");
  drawYard(f.location);
  const t = f.telemetry;
  document.getElementById("telem").innerHTML = `
    <dt>Lat / lon</dt><dd>${t.lat.toFixed(4)}, ${t.lon.toFixed(4)}</dd>
    <dt>Altitude</dt><dd>${t.alt_m} m</dd>
    <dt>Heading</dt><dd>${t.heading_deg}°</dd>
    <dt>Battery</dt><dd>${t.battery_pct}%</dd>
    <dt>Status</dt><dd>${t.docked ? "docked" : "airborne"}</dd>
    <dt>Zone</dt><dd>${f.location.replace("_", " ")}</dd>`;
  const visible = state.mission.alerts.filter((a) => a.frame_id <= f.frame_id);
  fillAlerts(visible);
}

function play() {
  clearInterval(state.timer);
  state.step = 0;
  showFrame(0);
  state.timer = setInterval(() => {
    state.step += 1;
    if (state.step >= state.mission.frames.length) {
      clearInterval(state.timer);
      fillAlerts(state.mission.alerts);
      return;
    }
    showFrame(state.step);
  }, 900);
}

function fillLogs() {
  document.getElementById("logs").innerHTML = state.mission.logs
    .map((l) => `<li>${l}</li>`)
    .join("");
}

function fillAlerts(alerts) {
  document.getElementById("alerts").innerHTML = alerts
    .slice()
    .reverse()
    .map(
      (a) => `<li class="${a.severity}">
        <span class="sev">${a.severity} · ${a.rule}</span>
        <strong>${a.title}</strong>
        <p>${a.message}</p>
        <p>${a.recommendation}</p>
      </li>`
    )
    .join("");
}

function fillIndex(frames) {
  document.getElementById("indexBody").innerHTML = frames
    .map((f) => {
      const objs = (f.detections || []).map((d) => d.label).join(", ") || "—";
      const cap = f.caption || "";
      return `<tr><td>${f.ts.slice(11, 16)}</td><td>${f.location}</td><td>${cap}</td><td>${objs}</td></tr>`;
    })
    .join("");
}

function bind() {
  document.getElementById("btnPlay").onclick = play;
  document.querySelectorAll(".tabs button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".tabs button").forEach((b) => b.classList.remove("on"));
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("on"));
      btn.classList.add("on");
      document.getElementById("tab-" + btn.dataset.tab).classList.add("on");
    };
  });
  document.getElementById("searchForm").onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const params = new URLSearchParams();
    if (fd.get("q")) params.set("q", fd.get("q"));
    if (fd.get("label")) params.set("label", fd.get("label"));
    if (fd.get("location")) params.set("location", fd.get("location"));
    const res = await fetch("/api/search?" + params.toString());
    const data = await res.json();
    fillIndex(data.frames);
  };
  document.getElementById("askForm").onsubmit = async (e) => {
    e.preventDefault();
    const q = new FormData(e.target).get("question");
    await ask(q);
  };
  document.querySelectorAll("[data-q]").forEach((b) => {
    b.onclick = () => ask(b.dataset.q);
  });
}

async function ask(question) {
  const box = document.getElementById("answer");
  box.textContent = "Retrieving from the frame index…";
  const res = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  const data = await res.json();
  box.innerHTML = `<p><b>${data.question}</b></p><p>${data.answer}</p>
    <p class="muted">tool: ${data.tool}${data.used_llm ? " · llm" : " · deterministic"}</p>`;
}

boot();
