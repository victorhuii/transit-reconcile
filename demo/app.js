"use strict";

const get = (id) => document.getElementById(id);
const percent = (value) => `${(value * 100).toFixed(1)}%`;
const clock = new Intl.DateTimeFormat("en-US", {timeZone: "America/New_York", hour: "numeric", minute: "2-digit", second: "2-digit"});

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function measure(label, value) {
  const element = node("div");
  element.append(node("dt", label), node("dd", value));
  return element;
}

function safeLink(label, url, host) {
  const source = new URL(url);
  if (source.protocol !== "https:" || source.hostname !== host) throw new Error("Unexpected source");
  const link = node("a", label);
  link.href = source.href;
  return link;
}

function drawAlignment(candidate, observations, names) {
  const canvas = get("alignment");
  const ctx = canvas.getContext("2d");
  const {width, height} = canvas;
  const range = Math.max(60, Math.ceil(Math.max(...candidate.matches.map((m) => Math.abs(m.residual_seconds))) / 60) * 60);
  const left = 63;
  const right = width - 25;
  const y = (seconds) => 19 + ((range - seconds) / (range * 2)) * (height - 63);
  const x = (index) => left + ((right - left) * index) / Math.max(1, observations.length - 1);
  ctx.fillStyle = "#f2f7fa";
  ctx.fillRect(0, 0, width, height);
  ctx.font = "15px system-ui";
  ctx.textAlign = "right";
  for (const label of [range, 0, -range]) {
    ctx.strokeStyle = label === 0 ? "#7d93a7" : "#d5e2ec";
    ctx.beginPath();
    ctx.moveTo(left, y(label));
    ctx.lineTo(right, y(label));
    ctx.stroke();
    ctx.fillStyle = "#43556a";
    ctx.fillText(`${label > 0 ? "+" : ""}${label}s`, left - 10, y(label) + 5);
  }
  const indexByRow = new Map(observations.map((observation, index) => [observation.source_row, index]));
  for (const match of candidate.matches) {
    const at = x(indexByRow.get(match.observation_row));
    ctx.strokeStyle = "#185c94";
    ctx.beginPath();
    ctx.moveTo(at, y(0));
    ctx.lineTo(at, y(match.residual_seconds));
    ctx.stroke();
    ctx.fillStyle = "#185c94";
    ctx.beginPath();
    ctx.arc(at, y(match.residual_seconds), 4.5, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = "#43556a";
  ctx.textAlign = "left";
  ctx.fillText(names[observations[0].stop_id] ?? observations[0].stop_id, left, height - 14);
  ctx.textAlign = "right";
  const last = observations.at(-1);
  ctx.fillText(names[last.stop_id] ?? last.stop_id, right, height - 14);
  canvas.setAttribute("aria-label", `Residuals for trip ${candidate.trip_id}. The matched stops table lists every value.`);
}

function renderAlignment(candidate, packet, names, buttons, index) {
  buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
  drawAlignment(candidate, packet.observations, names);
  get("matched").textContent = `${candidate.matches.length} of ${packet.observation_count} observations aligned · mean absolute residual ${candidate.mean_absolute_error_seconds.toFixed(1)} s · times shown in Boston local time`;
  get("stops").replaceChildren(...candidate.matches.map((match) => {
    const row = node("tr");
    const heading = node("th", names[match.stop_id] ?? match.stop_id);
    heading.scope = "row";
    row.append(heading);
    for (const value of [clock.format(match.observation_epoch * 1000), clock.format(match.schedule_epoch * 1000),
      match.residual_seconds, match.observation_row, match.stop_times_record]) row.append(node("td", value));
    return row;
  }));
  get("source-files").replaceChildren(
    safeLink("Observation archive", packet.observation_source.url, "performancedata.mbta.com"),
    ` · ${packet.observation_source.field} · zero-based Parquet rows · SHA-256 ${packet.observation_source.sha256.slice(0, 14)}…\n`,
    safeLink("Pinned GTFS archive", candidate.source.url, "cdn.mbtace.com"),
    ` · trips.txt record ${candidate.source.record} · SHA-256 ${candidate.source.sha256.slice(0, 14)}…`,
  );
}

function renderCase(data) {
  const item = data.examples[Number(get("case").value)];
  const result = item.output;
  const top = result.candidates[0];
  const issued = result.status === "candidate";
  const correct = item.evaluation_reference === top.trip_id;
  get("status").textContent = !issued ? "Deferred" : correct ? "Candidate matches reference" : "Issued candidate differs";
  let explanation = "Ordered stop and timing evidence recovers the held-out reference.";
  if (!issued) {
    const gap = result.candidates[1].score_seconds - top.score_seconds;
    explanation = `The ${gap.toFixed(1)} s score gap is inside the 35 s review margin. ${item.evaluation_reference ? "The displayed reference was withheld from ranking." : "This event has no exact reference in the active schedule."}`;
  } else if (!correct) {
    explanation = "The engine issued this candidate, but the held-out reference differs. Use the evidence to review the mismatch.";
  }
  get("result-explanation").textContent = explanation;
  get("decision").replaceChildren(measure("Service date", result.date),
    measure("Sequence lead", top.trip_id), measure("Nearest same stop", item.nearest),
    measure("Held-out reference", item.evaluation_reference ?? "Unavailable"),
    measure("Recorded CLI wall time", `${item.local_cli_ms.toFixed(1)} ms`));
  const buttons = result.candidates.map((candidate, index) => {
    const button = node("button", undefined, "trip");
    button.type = "button";
    const nearest = candidate.trip_id === item.nearest ? " · nearest" : "";
    button.append(node("span", `${index + 1}. Trip ${candidate.trip_id}${nearest}`),
      node("small", `Score ${candidate.score_seconds.toFixed(1)} s · ${percent(candidate.coverage)} stops aligned`));
    button.addEventListener("click", () => renderAlignment(candidate, result, data.stop_names, buttons, index));
    return button;
  });
  get("candidates").replaceChildren(...buttons);
  renderAlignment(top, result, data.stop_names, buttons, 0);
  get("request").textContent = JSON.stringify({
    tool: "explain_trip", snapshot: data.snapshot, day: result.date,
    event_key: result.event_key, masked: result.mode === "masked",
  }, null, 2);
}

function renderBenchmark(report) {
  const result = report.results;
  const metrics = [
    ["Nearest same stop", result.masked_baselines.nearest_same_stop_time],
    ["Ordered stop alignment", result.masked_baselines.ordered_stop_alignment],
    ["Alignment with review thresholds", result.masked_default],
  ];
  for (const [label, value] of metrics) {
    const row = node("tr");
    const heading = node("th", label);
    heading.scope = "row";
    row.append(heading, node("td", `${value.correct.toLocaleString()} / ${value.issued.toLocaleString()}`),
      node("td", percent(value.precision)), node("td", percent(value.coverage)));
    get("metrics").append(row);
  }
  get("cohort").textContent = `${result.masked_queries.toLocaleString()} masked groups from ${report.days.length} held-out dates. Ordered and nearest rankings issue on the same ${result.masked_baselines.ordered_stop_alignment.issued.toLocaleString()} groups. The review policy issues fewer.`;
  get("weak").textContent = `In the separate natural cohort, ${result.natural.disagreements} of ${result.natural.accepted_with_fingerprint} issued candidates with reconstructable archive fingerprints disagreed. Those fingerprints are weak references and cannot establish trip identity.`;
}

async function readJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("Recorded evidence is unavailable");
  return response.json();
}

async function start() {
  try {
    const [data, benchmark] = await Promise.all([readJson("recorded.json"), readJson("benchmark.json")]);
    if (data.snapshot !== benchmark.snapshot) throw new Error("Recorded outputs use different snapshots");
    for (const [index, example] of data.examples.entries()) {
      const option = node("option", example.title);
      option.value = index;
      get("case").append(option);
    }
    renderCase(data);
    renderBenchmark(benchmark);
    get("case").addEventListener("change", () => renderCase(data));
    get("loading").hidden = true;
    get("contents").hidden = false;
  } catch {
    get("loading").textContent = "Recorded evidence could not load. Reload the page or run the query locally.";
  }
}

start();
