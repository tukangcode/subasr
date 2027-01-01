// The AudioContext resamples the device to 16 kHz. Send 200 ms per message.
class Capture extends AudioWorkletProcessor {
  constructor() {
    super()
    this.block = new Float32Array(3200)
    this.used = 0
    this.stopped = false
    this.port.onmessage = () => {
      this.stopped = true
      if (this.used) this.port.postMessage(this.block.slice(0, this.used))
      this.port.postMessage(null)
    }
  }
  process(inputs) {
    if (this.stopped) return false
    const samples = inputs[0][0]
    if (samples) for (const value of samples) {
      this.block[this.used++] = Math.max(-1, Math.min(1, value))
      if (this.used === this.block.length) {
        this.port.postMessage(this.block)
        this.used = 0
      }
    }
    return true
  }
}
registerProcessor('capture', Capture)
