// The audio graph mixes to one channel and resamples to 16 kHz before this node.
class TabAudio extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Int16Array(1024);
    this.offset = 0;
  }

  process(inputs) {
    const samples = inputs[0][0];
    if (!samples) return true;
    for (const sample of samples) {
      this.block[this.offset++] = Math.max(-32768, Math.min(32767, sample * 32768));
      if (this.offset === this.block.length) {
        this.port.postMessage(this.block, [this.block.buffer]);
        this.block = new Int16Array(1024);
        this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor("tab-audio", TabAudio);
