const $ = (id) => document.getElementById(id);
const msg = $("admin-msg");

function cell(text) {
  const td = document.createElement("td");
  td.textContent = text;
  return td;
}

function renderServing(list) {
  const box = $("serving-box");
  box.innerHTML = "";

  if (!list.length) {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "No one is being served.";
    box.append(p);
    return;
  }

  const t = list[0];
  const big = document.createElement("div");
  big.className = "big-number";
  big.textContent = t.queue_number;

  const info = document.createElement("p");
  info.textContent = `${t.name} · ${t.service}`;

  const done = document.createElement("button");
  done.className = "btn success";
  done.textContent = "Mark completed";
  done.dataset.action = "complete";
  done.dataset.id = t.id;

  box.append(big, info, done);
}

function renderWaiting(list) {
  const body = $("waiting-body");
  body.innerHTML = "";

  if (!list.length) {
    const tr = document.createElement("tr");
    const td = cell("Queue is empty");
    td.colSpan = 6;
    td.className = "muted";
    tr.append(td);
    body.append(tr);
    return;
  }

  list.forEach((t) => {
    const tr = document.createElement("tr");

    const actions = document.createElement("td");
    const btn = document.createElement("button");
    btn.className = "btn danger small";
    btn.textContent = "Cancel";
    btn.dataset.action = "cancel";
    btn.dataset.id = t.id;
    actions.append(btn);

    tr.append(
      cell(t.queue_number),
      cell(t.name),
      cell(t.service),
      cell(t.phone),
      cell(t.created_at.slice(11, 16)),
      actions
    );
    body.append(tr);
  });
}

async function load() {
  try {
    const res = await fetch("/api/queue");
    if (res.status === 401) {
      window.location.href = "/admin/login";
      return;
    }
    const data = await res.json();

    $("s-waiting").textContent = data.stats.waiting;
    $("s-completed").textContent = data.stats.completed;
    $("s-cancelled").textContent = data.stats.cancelled;
    $("s-total").textContent = data.stats.total;

    renderServing(data.serving);
    renderWaiting(data.waiting);
  } catch (err) {
    msg.textContent = "Connection lost, retrying...";
  }
}

// Handle "Cancel" and "Mark completed" clicks (event delegation).
document.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;

  const { action, id } = btn.dataset;
  if (action === "cancel" && !confirm("Cancel this ticket?")) return;

  btn.disabled = true;
  const res = await fetch(`/api/admin/tickets/${id}/${action}`, { method: "POST" });
  const data = await res.json();
  msg.textContent = res.ok ? "Updated." : data.error || "Action failed.";
  await load();
});

// Complete the current customer and call the next one.
$("next-btn").addEventListener("click", async () => {
  const res = await fetch("/api/admin/next", { method: "POST" });
  const data = await res.json();
  msg.textContent = data.called ? `Now calling ${data.called}.` : "No customers waiting.";
  await load();
});

load();
setInterval(load, 3000);
