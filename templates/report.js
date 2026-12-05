"use strict";

const root = document.documentElement;
const data = JSON.parse(document.getElementById("report-data").textContent);
const charts = [];
const MINUS = "−";

function setTheme(choice, remember = true) {
  root.dataset.choice = choice;
  if (choice === "auto") delete root.dataset.theme;
  else root.dataset.theme = choice;
  if (remember) {
    try { localStorage.setItem("reportify-theme", choice); } catch (e) {}
  }
  markThemeButtons();
  paintCharts();
}

function markThemeButtons() {
  document.querySelectorAll("[data-choice-button]").forEach(button => {
    button.setAttribute("aria-pressed", button.dataset.choiceButton === root.dataset.choice);
  });
}

function token(name) {
  return getComputedStyle(root).getPropertyValue("--" + name).trim();
}

function seriesColor(index) {
  return index < 6 ? token("s" + (index + 1)) : token("oth");
}

function escapeHtml(text) {
  const entities = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
  return String(text ?? "").replace(/[&<>"]/g, char => entities[char]);
}

function numberFormat(decimals) {
  const format = new Intl.NumberFormat(data.lang, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return value => format.format(value).replace("-", MINUS);
}

function textLook() {
  return { color: token("ink2"), fontFamily: token("font-body"), fontSize: 12 };
}

function axisLook(text) {
  const line = { lineStyle: { color: token("axis") } };
  return {
    nameTextStyle: text,
    axisLine: line,
    axisTick: line,
    axisLabel: text,
    splitLine: { lineStyle: { color: token("grid") } },
  };
}

function tooltipLook(text) {
  return {
    backgroundColor: token("ink"),
    borderWidth: 0,
    borderRadius: parseFloat(token("r-small")),
    textStyle: { color: token("surface"), fontFamily: text.fontFamily, fontSize: 12.5 },
  };
}

function axis(name, text, gap) {
  return { name, nameLocation: "middle", nameGap: gap, ...axisLook(text) };
}

function xAxis(spec, text, format) {
  const base = axis(spec.x.label, text, 30);
  if (spec.kind === "scatter") {
    return { ...base, type: "value", scale: true, axisLabel: { ...text, formatter: format } };
  }
  return { ...base, type: "category", data: spec.x.values, splitLine: { show: false } };
}

function yAxis(spec, text, format) {
  const base = axis(spec.y.label, text, 44);
  return { ...base, type: "value", scale: spec.kind !== "bar", axisLabel: { ...text, formatter: format } };
}

function tooltip(spec, text, format) {
  const base = tooltipLook(text);
  if (spec.kind !== "scatter") return { ...base, trigger: "axis", valueFormatter: format };
  const [x, y] = [escapeHtml(spec.x.label), escapeHtml(spec.y.label)];
  const describe = point => `${point.marker}${escapeHtml(point.seriesName)}<br>`
    + `${x}: ${format(point.value[0])} · ${y}: ${format(point.value[1])}`;
  return { ...base, trigger: "item", formatter: describe };
}

function series(kind, item, index) {
  const color = seriesColor(index);
  const base = { name: item.name, type: kind, data: item.values, itemStyle: { color } };
  if (kind === "line") {
    const type = index === 1 ? [6, 4] : "solid";
    return { ...base, symbol: "circle", symbolSize: 6, lineStyle: { color, width: 2, type } };
  }
  if (kind === "bar") return { ...base, barMaxWidth: 36, itemStyle: { color, borderRadius: [3, 3, 0, 0] } };
  return { ...base, symbolSize: 9 };
}

function chartOption(spec) {
  const text = textLook();
  const format = numberFormat(spec.decimals);
  return {
    animationDuration: 300,
    textStyle: text,
    grid: { left: 60, right: 16, top: 40, bottom: 52 },
    legend: { top: 0, left: 0, textStyle: text, itemGap: 16 },
    tooltip: tooltip(spec, text, format),
    xAxis: xAxis(spec, text, format),
    yAxis: yAxis(spec, text, format),
    series: spec.series.map((item, index) => series(spec.kind, item, index)),
  };
}

function chartTheme() {
  const text = textLook();
  const axis = axisLook(text);
  const labelled = { label: { color: token("ink") } };
  return {
    color: [0, 1, 2, 3, 4, 5].map(seriesColor),
    backgroundColor: "transparent",
    textStyle: text,
    title: { textStyle: { color: token("ink") }, subtextStyle: text },
    legend: { textStyle: text },
    tooltip: tooltipLook(text),
    categoryAxis: axis,
    valueAxis: axis,
    timeAxis: axis,
    logAxis: axis,
    radar: { axisName: text, axisLine: axis.axisLine, splitLine: axis.splitLine, splitArea: { show: false } },
    sankey: labelled,
    pie: labelled,
    funnel: labelled,
    graph: labelled,
    tree: labelled,
  };
}

function withTokens(value) {
  if (typeof value === "string") return value.replace(/var\(--([\w-]+)\)/g, (match, name) => token(name));
  if (Array.isArray(value)) return value.map(withTokens);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, withTokens(item)]));
  }
  return value;
}

function paint({ chart, spec }) {
  if (!spec.option) {
    chart.setOption(chartOption(spec), true);
    return;
  }
  chart.setTheme(chartTheme());
  chart.setOption(withTokens(spec.option), true);
}

function paintCharts() {
  charts.forEach(paint);
}

function resizeCharts() {
  charts.forEach(({ chart }) => chart.resize());
}

function initCharts() {
  if (typeof echarts === "undefined") {
    data.charts.forEach(spec => {
      const box = document.getElementById(spec.id);
      box.classList.add("failed");
      box.textContent = spec.option ? data.customFailed : data.chartFailed;
    });
    return;
  }
  data.charts.forEach(spec => {
    const theme = spec.option ? chartTheme() : null;
    const chart = echarts.init(document.getElementById(spec.id), theme, { renderer: "svg" });
    charts.push({ chart, spec });
  });
  paintCharts();
}

function showView(views, index) {
  views.querySelectorAll(":scope > .pills button").forEach((button, i) => {
    button.setAttribute("aria-pressed", i === index);
  });
  views.querySelectorAll(":scope > .view").forEach((view, i) => { view.hidden = i !== index; });
  resizeCharts();
}

function plainText(text) {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

function searchTable(input) {
  const tools = input.parentNode;
  const rows = [...tools.nextElementSibling.querySelectorAll("tbody tr")];
  const wanted = plainText(input.value.trim());
  rows.forEach(row => { row.hidden = !plainText(row.textContent).includes(wanted); });
  const count = tools.querySelector(".count");
  count.textContent = count.dataset.text.replace("{n}", rows.filter(row => !row.hidden).length);
}

function sortTable(header) {
  const body = header.closest("table").tBodies[0];
  const descending = header.getAttribute("aria-sort") === "ascending";
  const key = row => row.cells[header.cellIndex].dataset.v;
  const compare = header.classList.contains("n")
    ? (a, b) => (a === "") - (b === "") || a - b
    : (a, b) => a.localeCompare(b, data.lang, { numeric: true });
  const rows = [...body.rows].sort((a, b) => compare(key(a), key(b)));
  body.append(...(descending ? rows.reverse() : rows));
  [...header.parentNode.cells].forEach(cell => cell.removeAttribute("aria-sort"));
  header.setAttribute("aria-sort", descending ? "descending" : "ascending");
}

function copyCode(button) {
  const text = button.closest(".code").querySelector("pre").textContent;
  const label = button.textContent;
  navigator.clipboard.writeText(text).then(() => {
    button.textContent = button.dataset.done;
    setTimeout(() => { button.textContent = label; }, 1500);
  });
}

let beforePrint = null;

function preparePrint() {
  const closed = [...document.querySelectorAll("details:not([open])")];
  const hidden = [...document.querySelectorAll(".view[hidden]")];
  beforePrint = { choice: root.dataset.choice, closed, hidden };
  closed.forEach(details => { details.open = true; });
  hidden.forEach(view => { view.hidden = false; });
  setTheme("light", false);
  resizeCharts();
}

function restoreAfterPrint() {
  if (!beforePrint) return;
  beforePrint.closed.forEach(details => { details.open = false; });
  beforePrint.hidden.forEach(view => { view.hidden = true; });
  setTheme(beforePrint.choice, false);
  resizeCharts();
  beforePrint = null;
}

document.querySelectorAll("[data-choice-button]").forEach(button => {
  button.addEventListener("click", () => setTheme(button.dataset.choiceButton));
});
document.querySelectorAll(".views").forEach(views => {
  views.querySelectorAll(":scope > .pills button").forEach((button, index) => {
    button.addEventListener("click", () => showView(views, index));
  });
});
document.querySelectorAll("table.sort th button").forEach(button => {
  button.addEventListener("click", () => sortTable(button.parentNode));
});
document.querySelectorAll(".tools input").forEach(input => {
  input.addEventListener("input", () => searchTable(input));
});
document.querySelectorAll("[data-copy]").forEach(button => {
  button.addEventListener("click", () => copyCode(button));
});
document.querySelectorAll("details").forEach(details => details.addEventListener("toggle", resizeCharts));
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paintCharts);
addEventListener("resize", resizeCharts);
addEventListener("beforeprint", preparePrint);
addEventListener("afterprint", restoreAfterPrint);

markThemeButtons();
initCharts();
