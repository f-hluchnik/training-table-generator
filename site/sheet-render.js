// Draws a training sheet from a plan.json, the same data the PDF is typeset from, so a page never
// shows a sheet the generator would not print (D-051, D-052). The visitor can colour days and log km,
// as on the printed sheet. The landing page's example and the generator page share this code.

// A press cycles a day through these marks, then back to blank. "event" is the red corner for
// something unexpected (illness, a trip), as on the author's sheets.
const MARKS = ["easy", "quality", "long", "event"];

// The km are coloured by how much of the plan they reach: green from 80 %, the share at which a
// week counts as done (D-006); yellow from 50 %; red below (the author's own colouring).
const LEVELS = [
  { share: 0.8, level: "full" },
  { share: 0.5, level: "part" },
  { share: 0, level: "low" },
];

// A band label (a month, a phase) never sets the height of its rows: it is fitted into its band as
// the PDF's is (D-044, D-048), at the largest size up to the table's text at which it fits, set
// along the band or across it, whichever is larger. A phase band whose word would fall below the
// readable size shows its short form (`rec.`). The PDF's numbers, relative to its 8 pt text:
const PDF_TEXT_PT = 8;
const PDF_TEXT_MM = (PDF_TEXT_PT * 25.4) / 72;
const BAND_CLEARANCE_EM = 0.6 / PDF_TEXT_MM; // 0.6 mm clear of the band's lines on every side
const MIN_BAND_LABEL_EM = 5 / PDF_TEXT_PT; // 5 pt: smaller is hard to read
const LINE_EM = 1; // the sheet's line height (`.sheet` in style.css): a label's extent across
const MEASURE_PX = 100; // text is measured at this size and scaled

function level(km, planned) {
  if (km === 0 || planned === 0) return "";
  return LEVELS.find(({ share }) => km >= share * planned).level;
}

function element(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (name === "class") node.className = value;
    else if (name === "style") node.style.cssText = value;
    else node.setAttribute(name, value);
  }
  node.append(...children);
  return node;
}

// A marker stroke is never quite straight; the same cell always leans the same way.
function tilt(seed) {
  return (((seed * 7919) % 17) / 8 - 1).toFixed(2) + "deg";
}

// Consecutive weeks with the same value share one band, as on the sheet.
function bands(weeks, key) {
  const result = [];
  for (const week of weeks) {
    const last = result[result.length - 1];
    if (last && last.label === week[key]) last.span += 1;
    else result.push({ label: week[key], span: 1, first: week.number });
  }
  return result;
}

function dayButton(day, weekday, week, text, diary) {
  const button = element("button", { type: "button", style: `--tilt: ${tilt(week.number * 7 + weekday)}` });
  button.append(element("span", {}, day.text));
  if (day.race) button.classList.add("race");
  const run = diary.runs && diary.runs[weekday];
  if (run) button.dataset.run = run;
  if (diary.event === weekday) button.dataset.event = "";

  const describe = () => {
    const state = button.dataset.run ? text.runs[button.dataset.run] : text.blank;
    const event = "event" in button.dataset ? `, ${text.event}` : "";
    button.setAttribute("aria-label", `${text.weekdays[weekday]} ${day.text}: ${state}${event}`);
  };
  const mark = () => ("event" in button.dataset ? "event" : button.dataset.run);
  button.addEventListener("click", () => {
    const next = MARKS[MARKS.indexOf(mark()) + 1];
    delete button.dataset.run;
    delete button.dataset.event;
    if (next === "event") button.dataset.event = "";
    else if (next) button.dataset.run = next;
    describe();
  });
  describe();
  return button;
}

// The gauge is a slider: press a box, or use the arrow keys, to log the week's km.
function gauge(week, boxes, text, diary) {
  const track = element("div", {
    class: "gauge-track",
    role: "slider",
    tabindex: "0",
    "aria-valuemin": "0",
    "aria-valuemax": String(boxes),
    style: `--boxes: ${boxes}`,
  });
  const cells = Array.from({ length: boxes }, () => element("span"));
  track.append(...cells);

  const set = (km) => {
    const value = Math.max(0, Math.min(boxes, km));
    track.dataset.km = value;
    track.dataset.level = level(value, week.planned_km);
    cells.forEach((cell, index) => cell.classList.toggle("done", index < value));
    track.setAttribute("aria-valuenow", String(value));
    track.setAttribute("aria-valuetext", text.km(value, week.planned_km));
    track.setAttribute("aria-label", text.gauge(week.number));
  };
  track.addEventListener("click", (event) => {
    const box = cells.indexOf(event.target) + 1;
    if (box > 0) set(box === Number(track.dataset.km) ? 0 : box);
  });
  const steps = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10 };
  track.addEventListener("keydown", (event) => {
    const km = Number(track.dataset.km);
    if (event.key in steps) set(km + steps[event.key]);
    else if (event.key === "Home") set(0);
    else if (event.key === "End") set(boxes);
    else return;
    event.preventDefault();
  });
  set(diary.km || 0);
  return track;
}

function header(plan, text) {
  const labels = plan.gauge.boxes / plan.gauge.label_every_km;
  const gaugeHead = element(
    "div",
    { class: "gauge-head", style: `--labels: ${labels}` },
    ...Array.from({ length: labels }, (_, index) =>
      element("span", {}, String((index + 1) * plan.gauge.label_every_km))
    )
  );
  return element(
    "thead",
    {},
    element(
      "tr",
      {},
      element("th", { class: "month" }),
      element("th", { class: "week" }),
      ...plan.labels.weekdays.map((day, index) =>
        element("th", { class: index === 0 ? "group" : "", abbr: text.weekdays[index] }, day)
      ),
      element("th", { class: "gauge group" }, gaugeHead),
      element("th", { class: "phase group" }),
      element("th", {}, "ER"),
      element("th", {}, "QR"),
      ...(plan.second_quality ? [element("th", {}, "QR2")] : []),
      element("th", { class: "end" }, "LR"),
      element("th", { class: "note" }, plan.labels.note)
    )
  );
}

// A band's cell. Its label sits out of the table's flow until `fitBandLabels` sizes it; `short` is
// the phase's short form, `""` for a month, which has none (D-044).
function bandCell(tag, kind, band, weeks, short = "", attributes = {}) {
  const end = band.first + band.span - 1 === weeks.length ? " reaches-end" : "";
  const label = element("span", { class: "band-label" }, element("span", { class: "rotated" }, band.label));
  const dataset = { "data-label": band.label, "data-short": short };
  return element(tag, { class: `${kind} band${end}`, rowspan: String(band.span), ...dataset, ...attributes }, label);
}

function body(plan, weeks, text, diary) {
  const months = new Map(bands(weeks, "month").map((band) => [band.first, band]));
  const phases = new Map(bands(weeks, "phase_label").map((band) => [band.first, band]));
  const rows = weeks.map((week) => {
    const row = element("tr");
    const month = months.get(week.number);
    if (month) row.append(bandCell("th", "month", month, weeks, "", { scope: "rowgroup" }));
    row.append(element("td", { class: "week" }, String(week.number)));
    week.days.forEach((day, index) => {
      const cell = element("td", { class: index === 0 ? "day group" : "day" });
      cell.append(dayButton(day, index, week, text, diary[week.number] || {}));
      row.append(cell);
    });
    row.append(element("td", { class: "gauge group" }, gauge(week, plan.gauge.boxes, text, diary[week.number] || {})));
    const phase = phases.get(week.number);
    if (phase) row.append(bandCell("td", "phase group", phase, weeks, week.phase_short));
    row.append(
      element("td", {}, week.easy.text),
      element("td", {}, week.quality.text),
      ...(plan.second_quality ? [element("td", {}, week.quality2 ? week.quality2.text : "–")] : []),
      element("td", { class: "end" }, week.long.text),
      element("td", { class: "note" }, week.note)
    );
    return row;
  });
  return element("tbody", {}, ...rows);
}

// The lines under the table, as the sheet prints them: paces, races, rules.
function footer(plan) {
  const line = (entries) => element("p", {}, ...entries.flatMap((entry, index) => (index ? [element("span", { class: "separator", "aria-hidden": "true" }), entry] : [entry])));
  const paces = plan.paces.map((pace) =>
    element("span", { class: "entry" }, element("b", { class: "data" }, pace.code), ": ", element("span", { class: "data" }, pace.pace), " ", element("i", {}, pace.label))
  );
  const races = plan.footer.races.map((race) =>
    element("span", { class: "entry" }, element("b", { class: "data" }, race.dates), `: ${race.name} `, element("i", {}, `(${race.details})`))
  );
  const rules = [...plan.footer.rules, plan.footer.success].map((rule) => element("span", { class: "entry" }, rule));
  const stages = plan.footer.pace_stages.map((stage) =>
    element("span", { class: "entry" }, element("b", { class: "data" }, stage.weeks), ": ", element("span", { class: "data" }, stage.text))
  );
  const lines = [paces, races, stages, rules].filter((entries) => entries.length); // a maintenance plan has no races
  return element("div", { class: "sheet-footer" }, ...lines.map(line));
}

// --- band labels ----------------------------------------------------------------

// The width of `text` per px of font size, in the sheet's typeface.
function textWidths(family) {
  const context = document.createElement("canvas").getContext("2d");
  context.font = `${MEASURE_PX}px ${family}`;
  return (text) => context.measureText(text).width / MEASURE_PX;
}

// The size at which `text` fits `along` × `across` px, up to `font`.
function fittingSize(text, along, across, font, widthOf) {
  return Math.min(font, along / widthOf(text), across / LINE_EM);
}

// `text` in whichever direction gives it the larger size; rotated when it is a tie, as in the PDF.
function bestFit(text, length, breadth, font, widthOf) {
  const rotated = fittingSize(text, length, breadth, font, widthOf);
  const horizontal = fittingSize(text, breadth, length, font, widthOf);
  return horizontal > rotated ? { text, rotated: false, size: horizontal } : { text, rotated: true, size: rotated };
}

// How one band's label is set: { text, rotated, size } (the PDF's `band-label`, plan.typ). `geometry`
// is the sheet as laid out, in px: a week row's height, a band's width, the table's text size.
function fitBandLabel(label, short, weeks, geometry, widthOf) {
  const clearance = BAND_CLEARANCE_EM * geometry.font;
  const length = weeks * geometry.row - 2 * clearance;
  const breadth = geometry.width - 2 * clearance;
  const word = bestFit(label, length, breadth, geometry.font, widthOf);
  if (!short || word.size >= MIN_BAND_LABEL_EM * geometry.font) return word;
  return bestFit(short, length, breadth, geometry.font, widthOf);
}

// The sheet's geometry as the screen shows it. The labels are out of the rows' flow, so the rows
// have their own height.
export function screenGeometry(paper) {
  const table = paper.querySelector(".sheet");
  const style = getComputedStyle(table);
  return {
    row: table.querySelector("tbody tr").getBoundingClientRect().height,
    width: table.querySelector("tbody .band").getBoundingClientRect().width,
    font: parseFloat(style.fontSize),
    family: style.fontFamily,
  };
}

// Sets every band's label for `geometry`. Synchronous, so it can run in `beforeprint`; the sheet's
// typeface must be loaded (`fitBandLabels` waits for it).
export function setBandLabels(paper, geometry) {
  const widthOf = textWidths(geometry.family);
  for (const cell of paper.querySelectorAll(".sheet .band")) {
    const { label, short } = cell.dataset;
    const fit = fitBandLabel(label, short, cell.rowSpan, geometry, widthOf);
    // The short form is an abbreviation of the word, which a screen reader can still give.
    const shown = fit.text === label ? element("span", {}, label) : element("abbr", { title: label }, fit.text);
    shown.classList.toggle("rotated", fit.rotated);
    shown.style.fontSize = `${fit.size.toFixed(2)}px`;
    cell.querySelector(".band-label").replaceChildren(shown);
  }
}

// Fits the band labels of a sheet on the page, once its typeface has loaded.
export async function fitBandLabels(paper) {
  const geometry = screenGeometry(paper);
  await document.fonts.load(`${geometry.font}px ${geometry.family}`);
  setBandLabels(paper, geometry);
}

// The visitor's words for the sheet's labels, read from the page, with the two that carry a number.
export function sheetText(raw) {
  return {
    ...raw,
    km: (km, planned) => raw.kmText.replace("{km}", km).replace("{planned}", planned),
    gauge: (number) => raw.gaugeText.replace("{week}", number),
  };
}

// The sheet as the page shows it: the table with its footer, in one block, as on the printed page.
// `diary` is a colouring already done, by week number: { runs: { weekday: mark }, event, km }.
export function renderSheet(plan, text, { diary = {}, title = false } = {}) {
  const table = element("table", { class: "sheet" }, element("caption", { class: "visually-hidden" }, text.caption));
  table.append(header(plan, text), body(plan, plan.weeks, text, diary));
  const paper = element("div", { class: "sheet-paper" });
  if (title) paper.append(element("h2", { class: "sheet-title" }, plan.title));
  paper.append(table, footer(plan));
  return paper;
}

export { element };
