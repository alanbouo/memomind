// Cuts a live audio stream at the speaker's pauses and hands over each piece as a WAV file.

const RATE = 16000
const FRAME = 2048 // 128 ms
const PAUSE_MS = 700 // silence that ends a piece
const MAX_MS = 14000 // someone who never pauses
const MIN_VOICED_MS = 350 // shorter is a cough or a click
const PRE_ROLL = 3 // frames kept from before the voice started
// Talking over the assistant: louder than what the microphone picks up of its own voice.
const BARGE_MIN = 0.03
const BARGE_RATIO = 3
const BARGE_FRAMES = 2 // about a quarter of a second

const frameMs = (FRAME / RATE) * 1000

function toWav(frames) {
  const samples = frames.reduce((n, f) => n + f.length, 0)
  const view = new DataView(new ArrayBuffer(44 + samples * 2))
  const text = (at, s) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)))
  text(0, 'RIFF'); view.setUint32(4, 36 + samples * 2, true); text(8, 'WAVE')
  text(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
  view.setUint32(24, RATE, true); view.setUint32(28, RATE * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true)
  text(36, 'data'); view.setUint32(40, samples * 2, true)
  let at = 44
  for (const frame of frames) for (const s of frame) { view.setInt16(at, Math.max(-1, Math.min(1, s)) * 0x7fff, true); at += 2 }
  return new Blob([view.buffer], { type: 'audio/wav' })
}

// onSegment(wavBlob, startedAt, voiceEndedAt). Returns a function that stops listening.
// While assistantSpeaking() is true, a voice that rises above the assistant's own echo calls
// onBarge(startedAt) and the piece being recorded starts over from that voice.
export function listen(stream, onSegment, { assistantSpeaking = () => false, onBarge = () => {} } = {}) {
  const context = new AudioContext({ sampleRate: RATE })
  const source = context.createMediaStreamSource(stream)
  const processor = context.createScriptProcessor(FRAME, 1, 1)
  let frames = []
  let before = []
  let voiced = 0
  let silent = 0
  let startedAt = 0
  let floor = 0.004 // background noise level, adjusted while nobody speaks
  let recent = [] // the last few frames, whatever happens
  let echo = 0 // how loud the assistant's own voice comes back through the microphone
  let loud = 0

  const flush = () => {
    if (voiced >= MIN_VOICED_MS) onSegment(toWav(frames), startedAt, Date.now() - silent)
    frames = []
    voiced = 0
    silent = 0
  }

  processor.onaudioprocess = (event) => {
    const frame = new Float32Array(event.inputBuffer.getChannelData(0))
    const level = Math.sqrt(frame.reduce((sum, s) => sum + s * s, 0) / frame.length)
    const speaking = level > Math.max(0.01, floor * 3)
    recent = [...recent, frame].slice(-(BARGE_FRAMES + PRE_ROLL))

    if (assistantSpeaking()) {
      if (level > Math.max(BARGE_MIN, echo * BARGE_RATIO)) loud += 1
      else { loud = 0; echo = echo * 0.9 + level * 0.1 }
      if (loud >= BARGE_FRAMES) {
        frames = recent.slice(-(loud + 1)) // the echo before this is not part of the sentence
        before = []
        voiced = loud * frameMs
        silent = 0
        startedAt = Date.now() - loud * frameMs
        loud = 0
        onBarge(startedAt)
        return
      }
    } else {
      loud = 0
      echo = 0
    }
    if (!frames.length) {
      if (!speaking) {
        floor = floor * 0.95 + level * 0.05
        before = [...before, frame].slice(-PRE_ROLL)
        return
      }
      startedAt = Date.now()
      frames = [...before]
      before = []
    }
    frames.push(frame)
    if (speaking) { voiced += frameMs; silent = 0 } else { silent += frameMs }
    if (silent >= PAUSE_MS || frames.length * frameMs >= MAX_MS) flush()
  }

  source.connect(processor)
  processor.connect(context.destination) // required for the processor to run; it outputs silence

  return () => {
    processor.onaudioprocess = null
    if (frames.length) flush()
    source.disconnect()
    processor.disconnect()
    context.close()
  }
}
