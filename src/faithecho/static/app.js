const labels = {
  en: {
    title: "Live captions", demo: "Sample service", latest: "↓ Back to live",
    show: "Show Swedish",
    smaller: "Smaller text", larger: "Larger text",
    connecting: "Connecting…", offline: "Reconnecting…", waiting: "Waiting for audio",
    live: "Connected", interrupted: "Interrupted",
    empty: "Captions will appear here as people speak.",
    paused: "Waiting for the audio feed to return…"
  },
  fr: {
    title: "Sous-titres", demo: "Service de démonstration", latest: "↓ Retour au direct",
    show: "Afficher le suédois",
    smaller: "Réduire le texte", larger: "Agrandir le texte",
    connecting: "Connexion…", offline: "Reconnexion…", waiting: "En attente du son",
    live: "En direct", interrupted: "Interrompu",
    empty: "Les sous-titres apparaîtront ici au fil des interventions.",
    paused: "En attente du retour du son…"
  }
};

const byId = id => document.getElementById(id);
const log = document.querySelector('[role="log"]');
const languages = document.querySelectorAll(".languages button");
const swedish = byId("swedish");
let source;
let copy;
let size = 1;

function reset() {
  log.textContent = "";
  byId("empty").hidden = false;
  byId("latest").hidden = true;
}

function statusText(state) {
  byId("status").dataset.state = state;
  byId("status").textContent = copy[state];
  byId("empty").textContent = state === "interrupted" ? copy.paused : copy.empty;
  if (state === "waiting" || state === "offline") reset();
}

function follow() {
  log.scrollTop = log.scrollHeight;
  byId("latest").hidden = true;
}

function append(text, original = "") {
  const following = byId("latest").hidden;
  // Source and translation can arrive separately. Keep consecutive deltas
  // together until Swedish starts again after translated text.
  let pair = log.lastElementChild;
  if (!pair || (original && pair.firstChild.textContent)) {
    pair = document.createElement("span");
    const sourceText = document.createElement("span");
    sourceText.lang = "sv";
    pair.append(document.createElement("span"), sourceText);
    log.append(pair);
  }
  if (text) {
    const first = !pair.previousElementSibling && !pair.firstChild.textContent;
    pair.firstChild.append(first ? text.trimStart() : text);
  }
  if (original) pair.lastChild.append(original);
  if (text || swedish.checked) byId("empty").hidden = true;
  // Drop whole pairs from the reading window. Also bound a long single utterance.
  while (log.textContent.length > 6000 && log.childElementCount > 1) {
    log.firstChild.remove();
  }
  if (log.textContent.length > 6000) {
    for (const part of pair.children) part.textContent = part.textContent.slice(-2500);
  }
  if (following) follow();
}

function subscribe(language) {
  source?.close();
  document.documentElement.lang = language;
  copy = labels[language];
  for (const id of ["title", "demo", "latest", "show"]) byId(id).textContent = copy[id];
  for (const id of ["smaller", "larger"]) byId(id).ariaLabel = copy[id];
  for (const button of languages) button.ariaPressed = String(button.lang === language);
  reset();
  statusText("connecting");
  source = new EventSource("/events/" + language);
  source.onmessage = event => {
    if (event.target !== source) return;
    const message = JSON.parse(event.data);
    if (message.status) {
      byId("demo").hidden = !message.demo;
      statusText(message.status);
    } else {
      append(message.text, message.sv);
    }
  };
  source.onerror = event => {
    if (event.target === source) statusText("offline");
  };
}

function resize(step) {
  size += step;
  log.style.setProperty("--size", (0.8 + size * 0.2) + "em");
  byId("smaller").disabled = size === 0;
  byId("larger").disabled = size === 4;
  if (byId("latest").hidden) follow();
}

for (const button of languages) {
  button.onclick = () => {
    if (button.lang !== document.documentElement.lang) subscribe(button.lang);
  };
}
log.onscroll = () => {
  byId("latest").hidden = log.scrollHeight - log.clientHeight - log.scrollTop < 10;
};
byId("latest").onclick = follow;
swedish.onchange = () => {
  log.classList.toggle("paired", swedish.checked);
  byId("empty").hidden = Boolean(log.innerText.trim());
  if (byId("latest").hidden) follow();
};
byId("smaller").onclick = () => resize(-1);
byId("larger").onclick = () => resize(1);
window.addEventListener("pagehide", () => { source?.close(); reset(); });
window.addEventListener("pageshow", () => subscribe(document.documentElement.lang));
