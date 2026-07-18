const qs = (selector) => document.querySelector(selector);

const fields = {
  token: qs("#accountToken"),
  guild: qs("#guildId"),
  channels: qs("#channelIds"),
  port: qs("#emulatorPort"),
  cooldown: qs("#stateCooldown"),
  teamMessage: qs("#teamMessage"),
  teamMessageTimes: qs("#teamMessageTimes"),
  teamMessageCooldown: qs("#teamMessageCooldown"),
};

const toast = qs("#toast");
let toastTimer = null;
let themeSaveTimer = null;

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 3000);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json();
  if (!response.ok || data.ok === false) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

function formatTime(seconds) {
  const mins = Math.floor(seconds / 60).toString().padStart(2, "0");
  const secs = Math.floor(seconds % 60).toString().padStart(2, "0");
  return `${mins}:${secs}`;
}

function applyTheme(color) {
  document.documentElement.style.setProperty("--neon", color);
  const rgb = color.match(/[a-f0-9]{2}/gi).map((part) => parseInt(part, 16));
  document.documentElement.style.setProperty("--neon-soft", `rgba(${rgb[0]}, ${rgb[1]}, ${rgb[2]}, 0.18)`);
}

function renderQueue(queue) {
  qs("#queueTitleCount").textContent = `${queue.length} waiting`;
  const list = qs("#queueList");
  list.innerHTML = "";

  if (!queue.length) {
    const empty = document.createElement("p");
    empty.className = "queue-empty";
    empty.textContent = "No team code queued";
    list.appendChild(empty);
    return;
  }

  queue.forEach((code, index) => {
    const chip = document.createElement("div");
    chip.className = "code-chip";
    chip.innerHTML = `<span>#${index + 1}</span><strong></strong>`;
    chip.querySelector("strong").textContent = code;
    list.appendChild(chip);
  });
}

function saveThemePreference(color) {
  clearTimeout(themeSaveTimer);
  themeSaveTimer = setTimeout(() => {
    api("/api/preferences", {
      method: "POST",
      body: JSON.stringify({ theme_color: color }),
    }).catch((error) => showToast(error.message));
  }, 250);
}

function updateStatus(status) {
  qs("#stateText").textContent = status.state;
  qs("#actionText").textContent = status.action;
  qs("#queueCount").textContent = status.queue_count;
  qs("#queueText").textContent = status.queue.length ? status.queue.join(", ") : "No team code queued";
  renderQueue(status.queue);
  qs("#attemptsText").textContent = status.join_attempts;
  qs("#lastCodeText").textContent = status.last_team_code ? `Last: ${status.last_team_code}` : "No joins yet";
  qs("#runtimeText").textContent = formatTime(status.uptime);
  qs("#listenerText").textContent = status.discord_started ? "Discord listener on" : "Discord listener off";
  qs("#screenState").textContent = status.state;
  qs("#botState").textContent = status.running ? "Running" : "Stopped";
  qs("#errorText").textContent = status.last_error || "None";

  const pill = qs("#runningPill");
  pill.textContent = status.running ? "Running" : "Stopped";
  pill.classList.toggle("running", status.running);

  const locked = status.discord_started;
  qs("#settingsLock").textContent = locked ? "Locked until restart" : "Editable before start";
  Object.values(fields).forEach((field) => {
    field.disabled = locked;
  });
}

async function loadConfig() {
  const config = await api("/api/config");
  fields.token.value = config.account_token || "";
  fields.guild.value = config.guild_id || "";
  fields.channels.value = config.channel_ids || "";
  fields.port.value = config.emulator_port || 5037;
  fields.cooldown.value = config.state_check_cooldown || 1;
  fields.teamMessage.value = config.team_message || "hi";
  fields.teamMessageTimes.value = config.team_message_times || 3;
  fields.teamMessageCooldown.value = config.team_message_cooldown ?? 8;
}

async function refreshStatus() {
  try {
    const status = await api("/api/status");
    updateStatus(status);
  } catch (error) {
    showToast(error.message);
  }
}

qs("#themeColor").addEventListener("input", (event) => {
  const color = event.target.value;
  applyTheme(color);
  localStorage.setItem("brawlAutoJoinTheme", color);
  saveThemePreference(color);
});

qs("#revealToken").addEventListener("click", () => {
  const isHidden = fields.token.type === "password";
  fields.token.type = isHidden ? "text" : "password";
  qs("#revealToken").textContent = isHidden ? "Hide" : "Show";
});

qs("#settingsForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("/api/config", {
      method: "POST",
      body: JSON.stringify({
        account_token: fields.token.value,
        guild_id: fields.guild.value,
        channel_ids: fields.channels.value,
        emulator_port: fields.port.value,
        state_check_cooldown: fields.cooldown.value,
        team_message: fields.teamMessage.value,
        team_message_times: fields.teamMessageTimes.value,
        team_message_cooldown: fields.teamMessageCooldown.value,
      }),
    });
    showToast("Settings saved");
    await refreshStatus();
  } catch (error) {
    showToast(error.message);
  }
});

qs("#startButton").addEventListener("click", async () => {
  try {
    const data = await api("/api/start", { method: "POST" });
    updateStatus(data.status);
    showToast("Bot started");
  } catch (error) {
    showToast(error.message);
  }
});

qs("#stopButton").addEventListener("click", async () => {
  try {
    const data = await api("/api/stop", { method: "POST" });
    updateStatus(data.status);
    showToast("Automation stopped");
  } catch (error) {
    showToast(error.message);
  }
});

async function loadTheme() {
  let savedTheme = localStorage.getItem("brawlAutoJoinTheme");
  try {
    const preferences = await api("/api/preferences");
    savedTheme = preferences.theme_color || savedTheme;
  } catch (error) {
    savedTheme = savedTheme || "#20f3ff";
  }
  qs("#themeColor").value = savedTheme;
  applyTheme(savedTheme);
  localStorage.setItem("brawlAutoJoinTheme", savedTheme);
}

loadTheme();

loadConfig()
  .then(refreshStatus)
  .catch((error) => showToast(error.message));

setInterval(refreshStatus, 1000);
