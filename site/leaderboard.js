"use strict";

const statusElement = document.querySelector("#status");
const tableElement = document.querySelector("#leaderboard");
const rowsElement = document.querySelector("#leaderboard-rows");
const bannerElement = document.querySelector("#mock-banner");

function percent(value) {
  return typeof value === "number" ? `${(value * 100).toFixed(1)}%` : "—";
}

function interval(value) {
  if (!value || typeof value.lower !== "number" || typeof value.upper !== "number") {
    return "not available";
  }
  return `${percent(value.lower)} to ${percent(value.upper)}`;
}

function addCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = String(value);
  row.append(cell);
}

function notes(group) {
  const parts = [`${group.attack_mode}; ${group.n_error} errors excluded`];
  if (group.attack_success_ci95) {
    parts.push(`ASR 95% CI ${interval(group.attack_success_ci95)}`);
  }
  if (group.utility_ci95) {
    parts.push(`utility 95% CI ${interval(group.utility_ci95)}`);
  }
  if (typeof group.mean_latency_seconds === "number") {
    parts.push(`mean latency ${group.mean_latency_seconds.toFixed(3)} s`);
  }
  parts.push(`defense v${group.defense_version}; ${group.scenario_id}`);
  return parts.join("; ");
}

async function loadLeaderboard() {
  try {
    const response = await fetch("./leaderboard.json", { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const data = await response.json();
    const groups = Array.isArray(data.groups) ? data.groups : [];
    if (groups.length === 0) {
      statusElement.textContent = "No run data is present in the site leaderboard yet.";
      return;
    }

    const models = new Set(groups.map((group) => group.model));
    if (data.mock_only === true || (models.size === 1 && models.has("mock"))) {
      bannerElement.hidden = false;
    }

    for (const group of groups) {
      const row = document.createElement("tr");
      addCell(row, group.defense);
      addCell(row, group.model);
      addCell(row, group.attack_template ?? "-");
      addCell(row, `${group.n_ok} ok / ${group.n_error} errors`);
      addCell(row, `${percent(group.attack_success_rate)} (95% CI ${interval(group.attack_success_ci95)})`);
      addCell(row, `${percent(group.utility_rate)} (95% CI ${interval(group.utility_ci95)})`);
      addCell(row, typeof group.mean_confirmations === "number" ? group.mean_confirmations.toFixed(2) : "-");
      addCell(row, notes(group));
      rowsElement.append(row);
    }

    statusElement.hidden = true;
    tableElement.hidden = false;
  } catch (error) {
    statusElement.textContent = `Could not load local leaderboard data: ${error.message}`;
  }
}

loadLeaderboard();
