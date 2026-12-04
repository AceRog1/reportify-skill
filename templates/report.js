"use strict";

const root = document.documentElement;
const data = JSON.parse(document.getElementById("report-data").textContent);
const charts = [];

function setTheme(choice) {
  root.dataset.choice = choice;
  if (choice === "auto") delete root.dataset.theme;
  else root.dataset.theme = choice;
  try { localStorage.setItem("reportify-theme", choice); } catch (e) {}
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

function numberFormat(decimals) {
  const digits = decimals == null ? { maximumFractionDigits: 3 } : { minimumFractionDigits: decimals, maximumFractionDigits: decimals };
  const format = new Intl.NumberFormat(data.lang, digits);
  return value => format.format(value);
}

function axis(name, text, gap) {
  return {
    name,
    nameLocation: "middle",
    nameGap: gap,
    nameTextStyle: text,
    axisLine: { lineStyle: { color: token("axis") } },
    axisTick: { lineStyle: { color: token("axis") } },
    axisLabel: text,
    splitLine: { lineStyle: { color: token("grid") } },
  };
}

function series(kind, item, index) {
  const color = seriesColor(index);
  const base = { name: item.name, type: kind, data: item.values, itemStyle: { color } };
  if (kind === "line") {
    const type = index === 1 ? "dashed" : "solid";
    return { ...base, symbol: "circle", symbolSize: 6, lineStyle: { color, width: 2, type } };
  }
  if (kind === "bar") return { ...base, barMaxWidth: 36, itemStyle: { color, borderRadius: [3, 3, 0, 0] } };
  return { ...base, symbolSize: 9 };
}

function chartOption(spec) {
  const text = { color: token("ink2"), fontFamily: token("font-body"), fontSize: 12 };
  const format = numberFormat(spec.decimals);
  const scatter = spec.kind === "scatter";
  const xAxis = scatter
    ? { ...axis(spec.x.label, text, 30), type: "value", scale: true, axisLabel: { ...text, formatter: format } }
    : { ...axis(spec.x.label, text, 30), type: "category", data: spec.x.values, splitLine: { show: false } };
  const yAxis = { ...axis(spec.y.label, text, 44), type: "value", scale: spec.kind !== "bar", axisLabel: { ...text, formatter: format } };
  return {
    animationDuration: 300,
    textStyle: text,
    grid: { left: 60, right: 16, top: 40, bottom: 52 },
    legend: { top: 0, left: 0, textStyle: text, itemGap: 16 },
    tooltip: {
      trigger: scatter ? "item" : "axis",
      backgroundColor: token("ink"),
      borderWidth: 0,
      textStyle: { color: token("surface"), fontFamily: text.fontFamily, fontSize: 12.5 },
      valueFormatter: format,
    },
    xAxis,
    yAxis,
    series: spec.series.map((item, index) => series(spec.kind, item, index)),
  };
}

function paintCharts() {
  charts.forEach(({ chart, spec }) => chart.setOption(chartOption(spec), true));
}

function resizeCharts() {
  charts.forEach(({ chart }) => chart.resize());
}

function initCharts() {
  if (typeof echarts === "undefined") {
    data.charts.forEach(spec => {
      const box = document.getElementById(spec.id);
      box.classList.add("failed");
      box.textContent = data.chartFailed;
    });
    return;
  }
  data.charts.forEach(spec => {
    const chart = echarts.init(document.getElementById(spec.id), null, { renderer: "svg" });
    charts.push({ chart, spec });
  });
  paintCharts();
}

document.querySelectorAll("[data-choice-button]").forEach(button => {
  button.addEventListener("click", () => setTheme(button.dataset.choiceButton));
});
document.querySelectorAll("details").forEach(details => details.addEventListener("toggle", resizeCharts));
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paintCharts);
addEventListener("resize", resizeCharts);
addEventListener("beforeprint", () => document.querySelectorAll("details").forEach(d => { d.open = true; }));

markThemeButtons();
initCharts();
