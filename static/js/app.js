"use strict";

const $ = (id) => document.getElementById(id);

const els = {
  url: $("url"), go: $("goBtn"), clear: $("clearBtn"),
  model: $("model"), language: $("language"), task: $("task"), hint: $("hint"),
  progressCard: $("progressCard"), phaseMsg: $("phaseMsg"), phasePct: $("phasePct"),
  progressFill: $("progressFill"), steps: $("steps"),
  metaCard: $("metaCard"), metaThumb: $("metaThumb"), metaTitle: $("metaTitle"),
  metaUploader: $("metaUploader"), metaDuration: $("metaDuration"),
  resultCard: $("resultCard"), resultStats: $("resultStats"), transcript: $("transcript"),
  viewToggle: $("viewToggle"), copy: $("copyBtn"),
  dlToggle: $("dlToggle"), dlMenu: $("dlMenu"), toast: $("toast"),
};

let segments = [];
let meta = {};
let evtSource = null;

// --------------------------------------------------------------------------- //
// helpers
// --------------------------------------------------------------------------- //
const pad = (n) => String(n).padStart(2, "0");

function fmtClock(sec) {
  sec = Math.max(0, sec || 0);
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = Math.floor(sec % 60);
  return h ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
}

function fmtStamp(sec, srt) {
  const ms = Math.round(sec * 1000);
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  const s = Math.floor((ms % 60000) / 1000);
  const r = ms % 1000;
  return `${pad(h)}:${pad(m)}:${pad(s)}${srt ? "," : "."}${String(r).padStart(3, "0")}`;
}

function setProgress(pct) {
  pct = Math.max(0, Math.min(100, pct));
  els.progressFill.style.width = pct + "%";
  els.phasePct.textContent = Math.round(pct) + "%";
}

function setStep(name) {
  const order = ["fetching_info", "loading_model", "transcribing", "done"];
  const idx = order.indexOf(name);
  els.steps.querySelectorAll("li").forEach((li) => {
    const i = order.indexOf(li.dataset.step);
    li.classList.toggle("active", i === idx);
    li.classList.toggle("complete", i < idx || name === "done");
  });
}

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.hidden = false;
  requestAnimationFrame(() => els.toast.classList.add("show"));
  setTimeout(() => {
    els.toast.classList.remove("show");
    setTimeout(() => (els.toast.hidden = true), 300);
  }, 5200);
}

function setBusy(busy) {
  els.go.classList.toggle("loading", busy);
  els.go.disabled = busy;
  els.url.disabled = busy;
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

// --------------------------------------------------------------------------- //
// transcript rendering
// --------------------------------------------------------------------------- //
function appendSegment(seg) {
  const div = document.createElement("div");
  div.className = "seg";
  div.innerHTML = `<span class="ts">${fmtClock(seg.start)}</span><span class="txt">${escapeHtml(seg.text)}</span>`;
  els.transcript.appendChild(div);
  els.transcript.scrollTop = els.transcript.scrollHeight;
}

function renderStats(d) {
  const speed = d.duration ? (d.duration / d.elapsed).toFixed(1) : "–";
  els.resultStats.innerHTML = [
    `<span class="stat">Dil: <b>${(d.language || "?").toUpperCase()}</b></span>`,
    `<span class="stat">Süre: <b>${fmtClock(d.duration)}</b></span>`,
    `<span class="stat">İşlem: <b>${d.elapsed}s</b></span>`,
    `<span class="stat">Hız: <b>${speed}×</b></span>`,
    `<span class="stat">Segment: <b>${d.segment_count}</b></span>`,
  ].join("");
}

// --------------------------------------------------------------------------- //
// SSE event handling
// --------------------------------------------------------------------------- //
function handleEvent(d) {
  switch (d.type) {
    case "status":
      els.phaseMsg.textContent = d.message;
      if (d.phase === "fetching_info") setProgress(5);
      else if (d.phase === "loading_model") setProgress(30);
      else if (d.phase === "transcribing") setProgress(35);
      setStep(d.phase);
      break;

    case "download_progress":
      els.phaseMsg.textContent = `Ses indiriliyor… (${d.percent}%)`;
      setProgress(5 + d.percent * 0.2);
      break;

    case "metadata":
      meta = d;
      els.metaCard.hidden = false;
      if (d.thumbnail) { els.metaThumb.src = d.thumbnail; els.metaThumb.style.display = ""; }
      else els.metaThumb.style.display = "none";
      els.metaTitle.textContent = d.title;
      els.metaTitle.href = d.webpage_url;
      els.metaUploader.textContent = d.uploader || "";
      els.metaDuration.textContent = d.duration ? fmtClock(d.duration) : "";
      els.metaDuration.style.display = d.duration ? "" : "none";
      break;

    case "model":
      els.phaseMsg.textContent = `Model hazır · ${d.model_size} · ${d.device.toUpperCase()} (${d.compute_type})`;
      break;

    case "language":
      els.phaseMsg.textContent = `Transkript oluşturuluyor · dil: ${d.language.toUpperCase()}`;
      break;

    case "segment":
      segments.push({ start: d.start, end: d.end, text: d.text });
      els.resultCard.hidden = false;
      appendSegment(d);
      setProgress(35 + d.progress * 0.64);
      break;

    case "done":
      segments = d.segments || segments;
      setProgress(100);
      setStep("done");
      els.phaseMsg.textContent = "Tamamlandı 🎉";
      els.resultCard.hidden = false;
      renderStats(d);
      setBusy(false);
      finish();
      break;

    case "error":
      showToast("Hata: " + d.message);
      els.progressCard.hidden = true;
      setBusy(false);
      finish();
      break;
  }
}

function finish() {
  if (evtSource) {
    evtSource.close();
    evtSource = null;
  }
}

// --------------------------------------------------------------------------- //
// run
// --------------------------------------------------------------------------- //
async function start() {
  const url = els.url.value.trim();
  if (!url) {
    showToast("Lütfen bir X video bağlantısı girin.");
    els.url.focus();
    return;
  }

  // reset state
  segments = [];
  els.transcript.innerHTML = "";
  els.resultCard.hidden = true;
  els.metaCard.hidden = true;
  els.progressCard.hidden = false;
  setProgress(0);
  setStep("fetching_info");
  els.phaseMsg.textContent = "Başlatılıyor…";
  setBusy(true);

  let job;
  try {
    const res = await fetch("/api/transcribe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        model: els.model.value,
        language: els.language.value,
        task: els.task.value,
      }),
    });
    job = await res.json();
    if (!res.ok) throw new Error(job.error || "İstek başarısız.");
  } catch (e) {
    showToast("Hata: " + e.message);
    els.progressCard.hidden = true;
    setBusy(false);
    return;
  }

  evtSource = new EventSource(`/api/stream/${job.job_id}`);
  evtSource.onmessage = (e) => {
    try { handleEvent(JSON.parse(e.data)); } catch (_) {}
  };
  evtSource.onerror = () => {
    // Normal close after the final event also lands here; only warn if unfinished.
    if (evtSource && els.go.disabled) {
      showToast("Bağlantı kesildi. Lütfen tekrar deneyin.");
      setBusy(false);
    }
    finish();
  };
}

// --------------------------------------------------------------------------- //
// downloads & view toggle
// --------------------------------------------------------------------------- //
function buildText() { return segments.map((s) => s.text).join(" ").trim(); }
function buildSrt() {
  return segments.map((s, i) =>
    `${i + 1}\n${fmtStamp(s.start, true)} --> ${fmtStamp(s.end, true)}\n${s.text}\n`
  ).join("\n");
}
function buildVtt() {
  return "WEBVTT\n\n" + segments.map((s) =>
    `${fmtStamp(s.start, false)} --> ${fmtStamp(s.end, false)}\n${s.text}\n`
  ).join("\n");
}

function safeName() {
  const base = (meta.title || "transcript").replace(/[^\p{L}\p{N}\-_ ]/gu, "").trim().slice(0, 60);
  return base || "transcript";
}

function download(fmt) {
  const map = { txt: buildText, srt: buildSrt, vtt: buildVtt };
  const blob = new Blob([map[fmt]()], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${safeName()}.${fmt}`;
  a.click();
  URL.revokeObjectURL(a.href);
  els.dlMenu.hidden = true;
}

// --------------------------------------------------------------------------- //
// wiring
// --------------------------------------------------------------------------- //
els.go.addEventListener("click", start);
els.url.addEventListener("keydown", (e) => { if (e.key === "Enter") start(); });
els.clear.addEventListener("click", () => { els.url.value = ""; els.url.focus(); });

els.viewToggle.addEventListener("click", (e) => {
  const btn = e.target.closest("button");
  if (!btn) return;
  els.viewToggle.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b === btn));
  els.transcript.classList.toggle("text-view", btn.dataset.view === "text");
});

els.copy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(buildText());
    els.copy.textContent = "Kopyalandı ✓";
    els.copy.classList.add("ok");
    setTimeout(() => { els.copy.textContent = "Kopyala"; els.copy.classList.remove("ok"); }, 1800);
  } catch (_) { showToast("Kopyalanamadı."); }
});

els.dlToggle.addEventListener("click", () => { els.dlMenu.hidden = !els.dlMenu.hidden; });
els.dlMenu.addEventListener("click", (e) => {
  const btn = e.target.closest("button");
  if (btn) download(btn.dataset.fmt);
});
document.addEventListener("click", (e) => {
  if (!e.target.closest(".dl-group")) els.dlMenu.hidden = true;
});

// Hide a broken thumbnail instead of showing an empty/broken image box.
els.metaThumb.addEventListener("error", () => { els.metaThumb.style.display = "none"; });

// Start in timestamped view; the toggle switches to plain text.
els.transcript.classList.remove("text-view");
