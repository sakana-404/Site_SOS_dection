(function () {
  "use strict";

  async function refreshEvents() {
    try {
      const response = await fetch("/api/events");
      const data = await response.json();
      if (!data.success) return;
      renderEvents(data.events);
      if (window.SOSMap) {
        window.SOSMap.events = activeEvents(data.events);
        window.SOSMap.render();
      }
    } catch (error) {
      console.warn("Unable to refresh events:", error);
    }
  }

  function activeEvents(events) {
    return events.filter((event) => (
      event.event_status === "已通報" || event.event_status === "處理中"
    ));
  }

  function renderEvents(events) {
    const active = activeEvents(events);
    const realtime = document.getElementById("realtime-list");
    if (realtime) {
      realtime.innerHTML = active.slice(0, 6).map((event) => (
        '<article class="event-card" data-status="' + escapeHtml(event.event_status) + '">' +
        '<span class="event-indicator" aria-hidden="true"></span>' +
        '<div class="event-card-content">' +
        "<strong>" + escapeHtml(event.event_type) + "</strong>" +
        "<span>" + escapeHtml(event.reported_at) + "</span>" +
        "<span>" + escapeHtml(event.camera_id) + "</span></div></article>"
      )).join("") || '<p class="empty">目前沒有通報資料</p>';
    }

    const log = document.getElementById("event-log");
    if (log) {
      log.innerHTML = events.map((event) => (
        "<tr><td>" + escapeHtml(event.reported_at) + "</td>" +
        "<td>" + escapeHtml(event.camera_id) + "</td>" +
        "<td>" + escapeHtml(event.event_type) + "</td>" +
        "<td>" + escapeHtml(event.event_status) + "</td></tr>"
      )).join("");
    }
  }

  function escapeHtml(value) {
    const node = document.createElement("div");
    node.textContent = value == null ? "" : String(value);
    return node.innerHTML;
  }

  const statusBadge = document.getElementById("connection-status");
  if (window.io) {
    const socket = io();
    socket.on("connect", function () {
      if (statusBadge) {
        statusBadge.textContent = "即時連線";
        statusBadge.classList.add("connected");
      }
    });
    socket.on("disconnect", function () {
      if (statusBadge) {
        statusBadge.textContent = "連線中斷";
        statusBadge.classList.remove("connected");
      }
    });
    socket.on("event_created", refreshEvents);
    socket.on("event_updated", refreshEvents);
  }

  document.querySelectorAll(".save-event").forEach((button) => {
    button.addEventListener("click", async function () {
      const row = button.closest("tr");
      const response = await fetch("/api/events/" + row.dataset.eventId, {
        method: "PATCH",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          status: row.querySelector(".status-select").value,
          details: row.querySelector(".details-input").value
        })
      });
      if (response.ok) button.textContent = "已儲存";
    });
  });

  setInterval(refreshEvents, 30000);
})();