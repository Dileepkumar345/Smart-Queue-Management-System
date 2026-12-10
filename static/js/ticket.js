const card = document.getElementById("ticket-card");
const ticketId = card.dataset.id;
const el = (id) => document.getElementById(id);
let timer = null;

const messages = {
  waiting: "Keep this page open. It updates automatically.",
  serving: "It's your turn! Please proceed to the counter.",
  completed: "Thank you for visiting us.",
  cancelled: "This ticket was cancelled. Please register again.",
};

async function refresh() {
  try {
    const res = await fetch(`/api/ticket/${ticketId}`);
    if (!res.ok) throw new Error("Ticket not found");
    const data = await res.json();

    el("t-status").textContent = data.status.toUpperCase();
    el("t-ahead").textContent = data.status === "waiting" ? data.ahead : "-";
    el("t-serving").textContent = data.now_serving || "None";
    el("t-message").textContent = messages[data.status] || "";

    if (data.status === "completed" || data.status === "cancelled") {
      clearInterval(timer);
    }
  } catch (err) {
    el("t-message").textContent = "Connection problem, retrying...";
  }
}

refresh();
timer = setInterval(refresh, 3000);
