import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Loader2, Mic, Square } from 'lucide-react'
import api from '../services/api'
import { listen } from '../utils/segmenter'

const MIN_WORDS = 4 // new words from the other side before the assistant is consulted
const CONTEXT_KEY = 'live_context'

const input = 'w-full px-3 py-2 rounded-lg text-sm border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-white'
const LABELS = { attente: 'on attend quelque chose de vous', anticipation: 'à anticiper', demande: 'votre demande' }
const clock = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}`

// Prototype: listens to a conversation and suggests what to say, as it happens.
function LiveAssistant() {
  const [enabled, setEnabled] = useState(null)
  const [running, setRunning] = useState(false)
  const [context, setContext] = useState(() => localStorage.getItem(CONTEXT_KEY) || '')
  const [withTab, setWithTab] = useState(true)
  const [language, setLanguage] = useState('fr')
  const [lines, setLines] = useState([])
  const [cards, setCards] = useState([])
  const [question, setQuestion] = useState('')
  const [thinking, setThinking] = useState(false)
  const [error, setError] = useState('')
  // The audio callbacks outlive renders: what they read lives in refs.
  const linesRef = useRef([])
  const cardsRef = useRef([])
  const contextRef = useRef(context)
  const newWords = useRef(0)
  const busy = useRef(false)
  const lastVoice = useRef(0)
  const startedAt = useRef(0)
  const stoppers = useRef([])

  useEffect(() => {
    api.get('/live').then((r) => setEnabled(r.data.enabled)).catch(() => setEnabled(false))
    return () => stop()
  }, [])

  const updateContext = (value) => {
    setContext(value)
    contextRef.current = value
    localStorage.setItem(CONTEXT_KEY, value)
  }

  const consult = async (ask = '') => {
    if (busy.current && !ask) return // it will be consulted again when it is free
    if (!ask) busy.current = true
    newWords.current = 0
    setThinking(true)
    const voiceEnd = lastVoice.current
    try {
      const { data } = await api.post('/live/assist', {
        lines: linesRef.current.map(({ who, text }) => ({ who, text })),
        context: contextRef.current,
        shown: cardsRef.current.map((c) => c.phrase).reverse(),
        ask,
      })
      if (data.type !== 'rien') {
        const card = { ...data, id: Date.now(), at: Date.now() - startedAt.current, delay: ask ? null : (Date.now() - voiceEnd) / 1000 }
        cardsRef.current = [card, ...cardsRef.current]
        setCards(cardsRef.current)
      }
      setError('')
    } catch (e) {
      setError(e.response?.data?.detail || "L'assistant n'a pas répondu")
    } finally {
      if (!ask) busy.current = false
      setThinking(false)
      if (!ask && newWords.current >= MIN_WORDS) consult()
    }
  }

  const heard = async (who, blob, from, voiceEnd) => {
    const form = new FormData()
    form.append('file', blob, 'segment.wav')
    form.append('language', language)
    try {
      const { data } = await api.post('/live/transcribe', form)
      if (!data.text) return
      linesRef.current = [...linesRef.current, { who, text: data.text, from }].sort((a, b) => a.from - b.from)
      setLines(linesRef.current)
      if (who !== 'Moi') {
        lastVoice.current = voiceEnd
        newWords.current += data.text.split(/\s+/).length
        if (newWords.current >= MIN_WORDS) consult()
      }
    } catch (e) {
      setError(e.response?.data?.detail || 'La transcription a échoué')
    }
  }

  const stop = () => {
    stoppers.current.forEach((s) => s())
    stoppers.current = []
    setRunning(false)
  }

  const start = async () => {
    setError('')
    const streams = []
    try {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      streams.push(mic)
      let tab = null
      if (withTab) {
        tab = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true })
        streams.push(tab)
        if (!tab.getAudioTracks().length) throw new Error('no-tab-audio')
      }
      startedAt.current = Date.now()
      // With the call's own audio, the two sides are known; with the microphone alone they are mixed.
      const sources = tab ? [[mic, 'Moi'], [new MediaStream(tab.getAudioTracks()), 'Interlocuteur']] : [[mic, 'Micro']]
      stoppers.current = [
        ...sources.map(([stream, who]) => listen(stream, (blob, from, end) => heard(who, blob, from, end))),
        () => streams.forEach((s) => s.getTracks().forEach((t) => t.stop())),
      ]
      setRunning(true)
    } catch (e) {
      streams.forEach((s) => s.getTracks().forEach((t) => t.stop()))
      setError(e.message === 'no-tab-audio'
        ? "Le son de l'onglet n'a pas été partagé : choisissez un onglet et cochez « Partager l'audio »."
        : "Impossible d'accéder au son. Vérifiez les autorisations du navigateur.")
    }
  }

  const ask = (e) => {
    e.preventDefault()
    if (!question.trim()) return
    consult(question.trim())
    setQuestion('')
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 p-4 sm:p-6">
      <div className="max-w-2xl mx-auto space-y-4">
        <div className="flex items-center justify-between">
          <Link to="/" className="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400 hover:underline"><ArrowLeft className="w-4 h-4" />MemoMind</Link>
          <p className="label-bracket">assistant en direct · prototype</p>
        </div>

        {enabled === false && <p className="text-sm text-red-600 dark:text-red-400">L’assistant en direct n’est pas activé pour ce compte.</p>}

        {!running && (
          <div className="space-y-3">
            <textarea className={input} rows={3} value={context} onChange={(e) => updateContext(e.target.value)} aria-label="Contexte de la conversation"
              placeholder="Contexte (facultatif) : qui vous êtes, avec qui vous parlez, ce que vous voulez obtenir, ce que l’assistant doit savoir." />
            <label className="flex items-start gap-2 text-sm text-gray-700 dark:text-gray-300">
              <input type="checkbox" className="mt-1" checked={withTab} onChange={(e) => setWithTab(e.target.checked)} />
              <span>Je suis en visio dans un onglet : capter aussi son son (Chrome, casque conseillé)</span>
            </label>
            <select className={input} value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Langue de la conversation">
              <option value="fr">Français</option>
              <option value="es">Espagnol</option>
              <option value="en">Anglais</option>
            </select>
            <p className="text-xs text-gray-500 dark:text-gray-400">Prévenez votre interlocuteur. L’audio est transcrit sur nos serveurs sans être conservé ; le texte est envoyé à l’IA. Rien n’est enregistré.</p>
          </div>
        )}

        <button onClick={running ? stop : start} disabled={!enabled}
          className={`w-full flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-bold disabled:opacity-50 ${running ? 'bg-red-600 text-white' : 'bg-primary-600 text-gray-900'}`}>
          {running ? <><Square className="w-4 h-4" />Arrêter</> : <><Mic className="w-4 h-4" />Écouter</>}
        </button>

        {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

        <form onSubmit={ask} className="flex gap-2">
          <input className={input} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Demander quelque chose…" aria-label="Demander quelque chose à l’assistant" />
          {thinking && <Loader2 className="w-5 h-5 mt-2 animate-spin text-primary-600" />}
        </form>

        <div className="space-y-3" aria-live="polite">
          {running && !cards.length && <p className="text-sm text-gray-500 dark:text-gray-400">J’écoute. Je n’affiche quelque chose que si c’est utile.</p>}
          {cards.map((c, i) => (
            <div key={c.id} className={`bg-white dark:bg-gray-800 p-4 rounded-lg border-2 ${i === 0 ? 'border-primary-500' : 'border-transparent opacity-60'}`}>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {LABELS[c.type]} · {clock(c.at)}{c.delay != null && ` · ${c.delay.toFixed(1)} s après la fin de la phrase`}
              </p>
              <p className="text-xl font-bold text-gray-900 dark:text-white mt-1">{c.titre}</p>
              <p className="text-gray-700 dark:text-gray-300 mt-1">{c.phrase}</p>
            </div>
          ))}
        </div>

        {lines.length > 0 && (
          <details className="text-sm text-gray-600 dark:text-gray-400">
            <summary className="cursor-pointer">Ce que j’ai entendu ({lines.length})</summary>
            <div className="mt-2 space-y-1">{lines.map((l, i) => <p key={i}><strong>{l.who}</strong> : {l.text}</p>)}</div>
          </details>
        )}
      </div>
    </div>
  )
}

export default LiveAssistant
