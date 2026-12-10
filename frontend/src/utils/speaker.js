// Reads a text aloud while it is still being written, one sentence at a time.

const LOCALES = { fr: 'fr-FR', es: 'es-ES', en: 'en-US' }
const SENTENCE = /^[\s\S]*?[.!?…](?=\s)/

export function createSpeaker({ language, onStart, onDone }) {
  const synth = window.speechSynthesis
  const lang = LOCALES[language] || LOCALES.fr
  let buffer = ''
  let pending = 0
  let ended = false // no more text is coming
  let cancelled = false
  let started = false
  const keep = [] // Chrome drops the events of utterances nothing refers to

  const settle = () => {
    if (ended && !pending && !cancelled) onDone()
  }

  const say = (sentence) => {
    const text = sentence.replace(/[*_#`]/g, '').trim()
    if (!text) return
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = lang
    const voices = synth.getVoices().filter((v) => v.lang.replace('_', '-') === lang)
    utterance.voice = voices.find((v) => v.localService) || voices[0] || null
    utterance.onstart = () => {
      if (!started) { started = true; onStart() }
    }
    utterance.onend = utterance.onerror = () => { pending -= 1; settle() }
    keep.push(utterance)
    pending += 1
    synth.speak(utterance)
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
      synth.cancel()
    },
  }
}
