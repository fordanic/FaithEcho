const examples = [
  ["Vi, eh, vi samlas här för att hjälpa varandra.",
   "We, um, we gather here to help one another."],
  ["Helig, helig, helig. Det vill jag verkligen betona.",
   "Holy, holy, holy. I really want to emphasize that."],
  ["I dag läser vi, öh, vi läser ur Johannes 3:16.",
   "Today we read, uh, we read from John 3:16."],
  ["Vi vet att det löftet gäller även i dag.",
   "We know that that promise still holds today."]
];

const byId = id => document.getElementById(id);
const current = byId("current");
const candidate = byId("candidate");
const swedish = byId("swedish");
const hold = byId("hold");
const labels = {
  live: "Connected", waiting: "Waiting for audio", interrupted: "Interrupted",
  offline: "Reconnecting…", demo: "Offline examples"
};
let index = 0;
let stream;
let held = false;
const pairs = [];
const limit = 2400;

function render() {
  const englishText = pairs.map(pair => pair.en).join("");
  const {text, edits} = editEnglish(englishText);
  current.replaceChildren();
  let offset = 0;
  for (const edit of edits) {
    const mark = document.createElement("mark");
    mark.textContent = englishText.slice(edit.start, edit.end);
    current.append(englishText.slice(offset, edit.start), mark);
    offset = edit.end;
  }
  current.append(englishText.slice(offset));
  candidate.textContent = text;
  swedish.textContent = pairs.map(pair => pair.sv).join("");
  const fillers = edits.filter(edit => edit.kind === "filler").length;
  const repeats = edits.length - fillers;
  byId("counts").textContent = !englishText ? "Waiting for English captions…" :
    !edits.length ? "No changes in this passage." :
    "Removed in this passage · " + fillers + (fillers === 1 ? " filler" : " fillers") +
    " · " + repeats + (repeats === 1 ? " repeat" : " repeats");
  for (const panel of [current, candidate, swedish]) panel.scrollTop = panel.scrollHeight;
}

function example(number) {
  index = (number + examples.length) % examples.length;
  const [sv, en] = examples[index];
  pairs.length = 0;
  pairs.push({sv, en});
  byId("position").textContent = (index + 1) + " of " + examples.length;
  render();
}

function setHeld(value) {
  held = value;
  hold.textContent = held ? "Resume live" : "Hold text";
  if (!held) render();
}

function reset() {
  pairs.length = 0;
  setHeld(false);
  hold.hidden = true;
}

function statusText(state) {
  byId("status").textContent = labels[state];
  byId("status").dataset.state = state;
  if (state === "waiting" || state === "offline") reset();
}

// As on the attendee page, new Swedish after English starts a pair.
// Retire both sides together, even while the reviewer holds the view.
function append({sv = "", text}) {
  let pair = pairs.at(-1);
  if (!pair || (sv && pair.en)) {
    pair = {sv: "", en: ""};
    pairs.push(pair);
  }
  pair.sv = (pair.sv + sv).slice(-limit);
  pair.en = (pair.en + text).slice(-limit);
  let sourceLength = 0;
  let translationLength = 0;
  for (let i = pairs.length - 1; i >= 0; i--) {
    sourceLength += pairs[i].sv.length;
    translationLength += pairs[i].en.length;
    if (sourceLength > limit || translationLength > limit) {
      pairs.splice(0, i + 1);
      break;
    }
  }
}

function connect() {
  reset();
  byId("examples").hidden = true;
  stream = new EventSource("/events/en");
  stream.onmessage = event => {
    if (event.target !== stream) return;
    const packet = JSON.parse(event.data);
    if (packet.demo) {
      stream.close();
      statusText("demo");
      byId("examples").hidden = false;
      example(0);
    } else if (packet.status) {
      statusText(packet.status);
    } else {
      append(packet);
      hold.hidden = false;
      if (!held) render();
    }
  };
  stream.onerror = () => statusText("offline");
}

byId("prev").onclick = () => example(index - 1);
byId("next").onclick = () => example(index + 1);
byId("highlight").onchange = event => current.classList.toggle("plain", !event.target.checked);
hold.onclick = () => setHeld(!held);
window.addEventListener("pagehide", () => { stream?.close(); reset(); });
window.addEventListener("pageshow", connect);
