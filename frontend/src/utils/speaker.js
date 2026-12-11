// Reads a text aloud while it is still being written, one sentence at a time:
// with our server's voice when it speaks the language, otherwise with the browser's.
import { fetchSpeech } from '../services/api'

const LOCALES = { fr: 'fr-FR', es: 'es-ES', en: 'en-US' }
const SENTENCE = /^[\s\S]*?[.!?…](?=\s)/
const RATE = 24000 // what the server sends
const LEAD = 0.15 // seconds of margin when playback starts or has run dry

let context = null

// Browsers only let a click unlock sound: call this from one.
export function unlockSpeech() {
  window.speechSynthesis?.speak(new SpeechSynthesisUtterance(''))
  context ||= new AudioContext({ sampleRate: RATE })
  context.resume()
}

// macOS lists novelty voices first ("Eddy", "Grandma"…): they are unbearable.
const GOOD = /premium|enhanced|améliorée|natural|neural|siri|google/i
const DECENT = /^(thomas|amélie|audrey|aurélie|marie|mónica|monica|paulina|jorge|samantha|daniel|karen)/i
const BAD = /^(eddy|flo|grandma|grandpa|jacques|reed|rocko|sandy|shelley|albert|bad news|bahh|bells|boing|bubbles|cellos|fred|good news|jester|junior|kathy|organ|ralph|superstar|trinoids|whisper|wobble|zarvox)/i
const score = (v) => (GOOD.test(v.name) ? 4 : 0) + (DECENT.test(v.name) ? 2 : 0) - (BAD.test(v.name) ? 8 : 0) + (v.localService ? 1 : 0)

function browserVoice(lang) {
  const voices = window.speechSynthesis.getVoices().filter((v) => v.lang.replace('_', '-') === lang)
  return voices.sort((a, b) => score(b) - score(a))[0] || null
}

export function createSpeaker({ language, server, onStart, onDone }) {
  const lang = LOCALES[language] || LOCALES.fr
  const abort = new AbortController()
  const sources = new Set()
  const keep = [] // Chrome drops the events of utterances nothing refers to
  let useServer = server && Boolean(context)
  let queue = Promise.resolve() // server sentences are fetched in order
  let playUntil = 0 // when the audio already scheduled ends
  let buffer = ''
  let pending = 0
  let ended = false // no more text is coming
  let cancelled = false
  let started = false

  const begin = () => {
    if (!started && !cancelled) { started = true; onStart() }
  }

  const settle = () => {
    if (ended && !pending && !cancelled) onDone()
  }

  const finished = () => { pending -= 1; settle() }

  const serverAudioPlayed = () =>
    new Promise((r) => setTimeout(r, Math.max(0, playUntil - (context?.currentTime || 0)) * 1000))

  const sayInBrowser = (text) => {
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = lang
    utterance.voice = browserVoice(lang)
    utterance.onstart = begin
    utterance.onend = utterance.onerror = finished
    keep.push(utterance)
    window.speechSynthesis.speak(utterance)
  }

  const play = (samples) => {
    const audio = context.createBuffer(1, samples.length, RATE)
    const channel = audio.getChannelData(0)
    for (let i = 0; i < samples.length; i += 1) channel[i] = samples[i] / 32768
    const source = context.createBufferSource()
    source.buffer = audio
    source.connect(context.destination)
    const at = Math.max(playUntil, context.currentTime + LEAD)
    playUntil = at + audio.duration
    sources.add(source)
    pending += 1
    source.onended = () => { sources.delete(source); finished() }
    source.start(at)
    begin()
  }

  const sayFromServer = async (text) => {
    let heard = false
    try {
      const response = await fetchSpeech(text, abort.signal)
      const reader = response.body.getReader()
      let rest = new Uint8Array(0)
      for (;;) {
        const { done, value } = await reader.read()
        if (done || cancelled) break
        const bytes = new Uint8Array(rest.length + value.length)
        bytes.set(rest)
        bytes.set(value, rest.length)
        const whole = bytes.length - (bytes.length % 2) // a sample is two bytes
        rest = bytes.slice(whole)
        if (whole) { play(new Int16Array(bytes.buffer, 0, whole / 2)); heard = true }
      }
    } catch {
      if (cancelled) return
      useServer = false // the browser takes over for the rest of the answer
      if (!heard) {
        await serverAudioPlayed() // let what is already playing end first
        if (!cancelled) { pending += 1; sayInBrowser(text) }
      }
    }
  }

  const say = (sentence) => {
    const text = sentence.replace(/[*_#`]/g, '').trim()
    if (!text) return
    pending += 1
    if (!server || !context) {
      sayInBrowser(text)
      return
    }
    queue = queue.then(async () => {
      if (cancelled) return
      if (useServer) {
        await sayFromServer(text)
        finished()
      } else {
        await serverAudioPlayed()
        if (!cancelled) sayInBrowser(text) // its own events call finished
      }
    })
  }

  return {
    push(text) {
      buffer += text
      let match
      while ((match = buffer.match(SENTENCE))) {
        say(match[0])
        buffer = buffer.slice(match[0].length)
      }
    },
    end() {
      say(buffer)
      buffer = ''
      ended = true
      settle()
    },
    cancel() {
      cancelled = true
      abort.abort()
      sources.forEach((s) => s.stop())
      window.speechSynthesis.cancel()
    },
  }
}
