// The audio subscription starts on a tap. Only this page owns its playback queue.
class Playback {
  constructor() {
    this.button = document.getElementById("listen");
    this.button.onclick = () => this.toggle();
    this.queue = [];
    this.enabled = false;
  }

  update(state) {
    const words = this.words;
    this.button.ariaPressed = String(this.enabled);
    this.button.querySelector("span").textContent = this.enabled ? words.stop : words.listen;
    const count = this.queue.length + (this.current ? 1 : 0);
    document.getElementById("audio-state").textContent = state ||
      (count > 1 ? count + " segments" : this.current ? words.playing : words.listening);
    document.getElementById("lag").textContent = this.current && !this.demo
      ? "≈ " + this.lag + words.delay : "";
  }

  reset(words) {
    this.words = words;
    this.stream?.close();
    this.stream = null;
    this.clear();
    this.button.disabled = !this.enabled;
    this.update(this.enabled ? words.connecting : words.headphones);
  }

  connected(demo) {
    this.demo = demo;
    this.button.disabled = false;
    if (demo) window.speechSynthesis?.getVoices();
    if (this.enabled && !this.stream) this.subscribe();
  }

  toggle() {
    if (this.enabled) {
      this.stop(this.words.headphones);
      return;
    }
    this.enabled = true;
    try {
      if (!this.demo) {
        const context = new AudioContext();
        this.context = context;
        context.resume().catch(() => {
          if (context === this.context) this.stop(this.words.failed);
        });
      }
      this.subscribe();
    } catch {
      this.stop(this.words.failed);
    }
  }

  stop(reason) {
    this.enabled = false;
    this.stream?.close();
    this.stream = null;
    this.clear();
    this.context?.close?.();
    this.context = null;
    this.update(reason);
  }

  clear() {
    this.queue.length = 0;
    const playing = this.current;
    this.current = null;
    if (!playing) return;
    if (playing.stop) {
      playing.onended = null;
      playing.stop();
      playing.disconnect();
    } else {
      window.speechSynthesis.cancel();
    }
  }

  subscribe() {
    this.update(this.words.connecting);
    const stream = new EventSource("/speech/" + document.documentElement.lang);
    this.stream = stream;
    stream.onerror = () => {
      if (this.stream !== stream) return;
      this.clear();
      this.update(this.words.offline);
    };
    stream.onmessage = event => {
      if (this.stream !== stream) return;
      const packet = JSON.parse(event.data);
      if (packet.ready) {
        this.rate = packet.ready;
        this.update();
      } else if (packet.pcm || packet.sample) {
        this.queue.push({...packet, received: performance.now()});
        this.playNext();
      } else {
        this.update(this.words.missed);
      }
    };
  }

  playNext() {
    if (this.current || !this.queue.length) {
      this.update();
      return;
    }
    const next = this.queue.shift();
    try {
      if (this.demo) {
        // Only the offline, scripted preview uses a voice installed on this device.
        const lang = document.documentElement.lang;
        const voice = speechSynthesis.getVoices().find(v => v.localService && v.lang.startsWith(lang));
        if (!voice) return this.stop(this.words.noVoice);
        const line = new SpeechSynthesisUtterance(next.sample);
        line.voice = voice;
        line.lang = voice.lang;
        this.current = line;
        line.onend = () => this.finished(line);
        line.onerror = () => { if (this.current === line) this.stop(this.words.failed); };
        speechSynthesis.speak(line);
      } else {
        const bytes = atob(next.pcm);
        const buffer = this.context.createBuffer(1, bytes.length / 2, this.rate);
        const channel = buffer.getChannelData(0);
        for (let i = 0; i < channel.length; i++) {
          const value = bytes.charCodeAt(2 * i) | (bytes.charCodeAt(2 * i + 1) << 8);
          channel[i] = (value >= 32768 ? value - 65536 : value) / 32768;
        }
        const node = this.context.createBufferSource();
        node.buffer = buffer;
        node.connect(this.context.destination);
        node.onended = () => this.finished(node);
        this.current = node;
        this.lag = Math.round(next.lag + (performance.now() - next.received) / 1000);
        node.start();
      }
      this.update();
    } catch {
      this.stop(this.words.failed);
    }
  }

  finished(playing) {
    if (playing !== this.current) return;
    playing.disconnect?.();
    this.current = null;
    this.playNext();
  }
}
