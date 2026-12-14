import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Loader2, Mic, Square } from 'lucide-react'
import api from '../services/api'
import { listen } from '../utils/segmenter'

const MIN_WORDS = 4 // new words from the other side before the assistant is consulted
const CONTEXT_KEY = 'live_context'

const input = 'w-full px-3 py-2 rounded-lg text-sm border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-white'
const LABELS = { attente: 'on attend quelque chose de vous', anticipation: 'à anticiper', demande: 'votre demande' }
const clock = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}`

// Prototype: listens to a conversation and suggests what to say, as it happens.
function LiveAssistant({ enabled }) {
  const [running, setRunning] = useState(false)
  const [context, setContext] = useState(() => localStorage.getItem(CONTEXT_KEY) || '')
  const [withTab, setWithTab] = useState(true)
  const [language, setLanguage] = useState('') // '' = detect
  const [quietAt, setQuietAt] = useState(null) // last time the assistant looked and had nothing to say
  const [lines, setLines] = useState([])
  const [cards, setCards] = useState([])
  const [question, setQuestion] = useState('')
  const [thinking, setThinking] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState('') // '' = not asked yet, 'saving', 'done', 'declined'
  // The audio callbacks outlive renders: what they read lives in refs.
  const linesRef = useRef([])
  const cardsRef = useRef([])
  const contextRef = useRef(context)
  const languageRef = useRef('')
  const newWords = useRef(0)
  const busy = useRef(false)
  const lastVoice = useRef(0)
  const startedAt = useRef(0)
  const stoppers = useRef([])

  useEffect(() => () => stop(), [])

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
      }, { timeout: 20000 }) // a request that never returns would silence the assistant for good
      setQuietAt(data.type === 'rien' ? Date.now() - startedAt.current : null)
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
    form.append('language', languageRef.current)
    try {
      const { data } = await api.post('/live/transcribe', form)
      if (!data.text) return
      linesRef.current = [...linesRef.current, { who, text: data.text, from, at: from - startedAt.current }].sort((a, b) => a.from - b.from)
      setLines(linesRef.current)
      if (who !== 'Moi') {
        lastVoice.current = voiceEnd
        newWords.current += data.text.split(/\s+/).length
        // A question is worth looking at however short ("Combien ?").
        if (data.text.includes('?')) newWords.current = Math.max(newWords.current, MIN_WORDS)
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

  // The conversation as text, to keep it with the other memos. Never the audio: it is not kept.
  const saveAsMemo = async () => {
    const heard = linesRef.current
    setSaved('saving')
    setError('')
    try {
      await api.post('/transcripts/import', {
        filename: `Conversation du ${new Date(startedAt.current).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long' })}`,
        text: heard.map((l) => `${l.who}: ${l.text}`).join('\n'),
        json_response: {
          utterances: heard.map((l, i) => ({ speaker: l.who, text: l.text, start: l.at, end: heard[i + 1]?.at ?? l.at + 2000 })),
        },
      })
      setSaved('done')
    } catch (e) {
      setSaved('')
      setError(e.response?.data?.detail || "L'enregistrement a échoué")
    }
  }

  const start = async () => {
    setError('')
    setSaved('')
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
      startedAt.current = startedAt.current || Date.now() // stop and restart keep one timeline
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
    <div className="space-y-4">
        {!running && (
          <div className="space-y-3">
            <textarea className={input} rows={3} value={context} onChange={(e) => updateContext(e.target.value)} aria-label="Contexte de la conversation"
              placeholder="Contexte (facultatif) : qui vous êtes, avec qui vous parlez, ce que vous voulez obtenir, ce que l’assistant doit savoir." />
            <label className="flex items-start gap-2 text-sm text-gray-700 dark:text-gray-300">
              <input type="checkbox" className="mt-1" checked={withTab} onChange={(e) => setWithTab(e.target.checked)} />
              <span>Je suis en visio dans un onglet : capter aussi son son (Chrome, casque conseillé)</span>
            </label>
            <p className="text-xs text-gray-500 dark:text-gray-400">Prévenez votre interlocuteur. L’audio est transcrit sur nos serveurs sans être conservé ; le texte est envoyé à l’IA. Rien n’est enregistré, sauf si vous choisissez de garder le texte à la fin.</p>
          </div>
        )}

        <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
          Langue
          <select className={input} value={language} onChange={(e) => { setLanguage(e.target.value); languageRef.current = e.target.value }}>
            <option value="">Automatique</option>
            <option value="fr">Français</option>
            <option value="es">Espagnol</option>
            <option value="en">Anglais</option>
          </select>
        </label>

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
          {running && (
            <p className="text-sm text-gray-500 dark:text-gray-400">
              {quietAt != null ? `J’écoute. Rien à ajouter à ${clock(quietAt)}.` : 'J’écoute. Je n’affiche quelque chose que si c’est utile.'}
            </p>
          )}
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

        {!running && lines.length > 0 && saved !== 'declined' && (
          <div className="bg-white dark:bg-gray-800 p-4 rounded-lg space-y-3">
            {saved === 'done' ? (
              <p className="text-sm text-gray-800 dark:text-gray-200">Conversation enregistrée dans vos mémos (le texte seulement, sans l’audio). <Link to="/" className="underline">Voir mes mémos</Link></p>
            ) : (
              <>
                <p className="text-sm text-gray-800 dark:text-gray-200">Garder cette conversation comme mémo ? Seul le texte est enregistré, avec un titre et un résumé.</p>
                <div className="flex gap-2">
                  <button onClick={saveAsMemo} disabled={saved === 'saving'} className="px-4 py-2 rounded-lg font-bold bg-primary-600 text-gray-900 disabled:opacity-50">
                    {saved === 'saving' ? 'Enregistrement…' : 'Enregistrer'}
                  </button>
                  <button onClick={() => setSaved('declined')} className="px-4 py-2 rounded-lg bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">Non merci</button>
                </div>
              </>
            )}
          </div>
        )}

        {lines.length > 0 && (
          <details className="text-sm text-gray-600 dark:text-gray-400">
            <summary className="cursor-pointer">Ce que j’ai entendu ({lines.length})</summary>
            <div className="mt-2 space-y-1">
              {lines.map((l, i) => (
                <p key={i}><span className="font-mono text-xs text-gray-500 dark:text-gray-400 mr-2">{clock(l.at)}</span><strong>{l.who}</strong> : {l.text}</p>
              ))}
            </div>
          </details>
        )}
    </div>
  )
}

export default LiveAssistant
