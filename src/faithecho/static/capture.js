const start = document.getElementById("start");
const stop = document.getElementById("stop");
const state = document.getElementById("status");
const message = document.getElementById("message");
const level = document.getElementById("level");
const receiverError = "Check that the sermon server is waiting for audio on the same RTMP port, then try again.";
let current;

function show(label, detail, mode = "") {
  state.textContent = label;
  state.dataset.state = mode;
  message.textContent = detail;
}

function finish(session, error) {
  if (!session || session !== current) return;
  current = null;
  session.stream?.getTracks().forEach(track => track.stop());
  session.node?.port.close();
  session.context?.close();
  session.socket?.close();
  level.value = 0;
  stop.hidden = true;
  start.hidden = false;
  start.disabled = false;
  if (error) show("Capture stopped", error, "interrupted");
  else show("Stopped", "Sharing ended. Start again to choose a tab.");
}

async function begin() {
  if (current) return;
  const session = {};
  current = session;
  start.disabled = true;
  show("Choosing a tab", "Select the service tab and enable tab audio.");
  try {
    const stream = await navigator.mediaDevices.getDisplayMedia({
      video: true,
      audio: {suppressLocalAudioPlayback: false},
      selfBrowserSurface: "exclude",
      surfaceSwitching: "exclude",
      systemAudio: "exclude"
    });
    if (session !== current) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    session.stream = stream;
    const [video] = stream.getVideoTracks();
    if (video?.getSettings().displaySurface !== "browser") {
      return finish(session, "Choose a Chrome tab instead of a window or screen.");
    }
    // Keep the picker session alive for Chrome's Stop sharing control. Never send pixels.
    video.enabled = false;
    const [audio] = stream.getAudioTracks();
    if (!audio) return finish(session, "Enable Share tab audio when you choose the tab.");
    for (const track of stream.getTracks()) {
      track.onended = () => finish(session);
    }

    start.hidden = true;
    stop.hidden = false;
    show("Connecting", "Waiting for the local audio receiver…");
    const context = session.context = new AudioContext({sampleRate: 16000});
    await context.resume();
    await context.audioWorklet.addModule("/pcm.js");
    if (session !== current) return;
    const node = session.node = new AudioWorkletNode(context, "tab-audio", {
      channelCount: 1, channelCountMode: "explicit", numberOfOutputs: 0
    });
    node.onprocessorerror = () => finish(session, "Audio processing stopped. Try sharing again.");
    const source = context.createMediaStreamSource(new MediaStream([audio]));
    const socket = session.socket = new WebSocket("ws://" + location.host + "/audio");
    socket.onopen = () => {
      if (session === current) source.connect(node);
    };
    socket.onmessage = event => {
      if (session === current && event.data === "live") {
        show("Streaming", "If the meter stays flat, play or unmute the shared tab. Stop capture when you finish.", "live");
      }
    };
    socket.onclose = event => finish(session, event.code === 4001
      ? "Another tab is sending audio. Stop that capture first."
      : receiverError);
    node.port.onmessage = ({data}) => {
      if (session !== current || socket.readyState !== WebSocket.OPEN) return;
      if (socket.bufferedAmount > 32000) {
        return finish(session, "The receiver fell behind. Check the server and try again.");
      }
      socket.send(data);
      let peak = 0;
      for (const sample of data) peak = Math.max(peak, Math.abs(sample));
      level.value = Math.max(peak / 32768, level.value * .7);
    };
  } catch (error) {
    finish(session, error.name === "NotAllowedError"
      ? "Sharing was cancelled or blocked. Allow tab sharing in Chrome and try again."
      : "Could not capture audio. Check Chrome permissions and try again.");
  }
}

start.onclick = begin;
stop.onclick = () => finish(current);
window.addEventListener("pagehide", () => finish(current));
if (!navigator.mediaDevices?.getDisplayMedia || !window.AudioWorkletNode) {
  start.disabled = true;
  show("Unavailable", "Open this page in desktop Chrome on the computer running FaithEcho.", "interrupted");
}
