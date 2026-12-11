import { useEffect, useRef, useState } from 'react'
import { Loader2, Mic, Square, VolumeX } from 'lucide-react'
import api, { streamTalk } from '../services/api'
import { listen } from '../utils/segmenter'
import { createSpeaker, unlockSpeech } from '../utils/speaker'

const input = 'w-full px-3 py-2 rounded-lg text-sm border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-white'
const TOOLS = { search_memos: 'Je cherche dans vos mémos…', read_memo: 'Je lis un mémo…' }
const STATUS = { listening: 'Je vous écoute', thinking: 'Je réfléchis…', speaking: 'Je parle (parlez pour m’interrompre)' }

// Prototype: talk to it, it answers out loud.
function VoiceAssistant({ enabled, voices = [] }) {
  const [running, setRunning] = useState(false)
  const [status, setStatus] = useState('listening')
  const [messages, setMessages] = useState([])
  const [language, setLanguage] = useState('fr')
  const [question, setQuestion] = useState('')
  const [looking, setLooking] = useState('')
  const [delay, setDelay] = useState(null)
  const [error, setError] = useState('')
  // The audio callbacks outlive renders: what they read lives in refs.
  const messagesRef = useRef([])
  const languageRef = useRef('fr')
  const voicesRef = useRef(voices)
  voicesRef.current = voices
  const turn = useRef(null) // the answer being written or spoken: { abort, speaker, spoke }
  const quietSince = useRef(0)
  const stopListening = useRef(null)
  const bottom = useRef(null)

  useEffect(() => () => { interrupt(); stopListening.current?.() }, [])
  useEffect(() => { bottom.current?.scrollIntoView({ block: 'nearest' }) }, [messages, looking])

  const show = (list) => {
    messagesRef.current = list
    setMessages(list)
  }

  // from: when the person started talking over it, so that their sentence is kept.
  const interrupt = (from) => {
    turn.current?.abort.abort()
    turn.current?.speaker.cancel()
    // Only if it was audible: otherwise this would discard what the person is still saying.
    if (from) quietSince.current = from - 1
    else if (turn.current?.spoke) quietSince.current = Date.now()
    turn.current = null
    setLooking('')
    setStatus('listening')
  }

  const respond = async (history, voiceEnd) => {
    interrupt()
    show(history)
    setError('')
    setStatus('thinking')
    const current = { abort: new AbortController(), spoke: false }
    const mine = () => turn.current === current
    current.speaker = createSpeaker({
      language: languageRef.current,
      server: voicesRef.current.includes(languageRef.current),
      onStart: () => {
        if (!mine()) return
        current.spoke = true
        setStatus('speaking')
        if (voiceEnd) setDelay((Date.now() - voiceEnd) / 1000)
      },
      onDone: () => {
        if (!mine()) return
        turn.current = null
        quietSince.current = Date.now()
        setStatus('listening')
      },
    })
    turn.current = current
    let answer = ''
    try {
      await streamTalk(history, {
        signal: current.abort.signal,
        onText: (text) => {
          if (!mine()) return
          answer += text
          setLooking('')
          show([...history, { role: 'assistant', content: answer }])
          current.speaker.push(text)
        },
        onTool: (name) => mine() && setLooking(TOOLS[name] || 'Je cherche…'),
      })
      if (mine()) current.speaker.end()
    } catch (e) {
      if (!mine()) return
      interrupt()
      setError(e.message || "L'assistant n'a pas répondu")
    }
  }

  const ask = (text, voiceEnd) => {
    const history = messagesRef.current
    const last = history[history.length - 1]
    // Still silent when the person goes on: it was one sentence with a pause in it.
    if (turn.current && !turn.current.spoke && last?.role === 'user') {
      respond([...history.slice(0, -1), { role: 'user', content: `${last.content} ${text}` }], voiceEnd)
    } else {
      respond([...history, { role: 'user', content: text }], voiceEnd)
    }
  }

  const heard = async (blob, from, voiceEnd) => {
    // Its own voice, picked up by the microphone, must not become a question.
    const ownVoice = () => turn.current?.spoke || from < quietSince.current
    if (ownVoice()) return
    const form = new FormData()
    form.append('file', blob, 'segment.wav')
    form.append('language', languageRef.current)
    try {
      const { data } = await api.post('/live/transcribe', form)
      if (data.text && !ownVoice()) ask(data.text, voiceEnd)
    } catch (e) {
      setError(e.response?.data?.detail || 'La transcription a échoué')
    }
  }

  const stop = () => {
    interrupt()
    stopListening.current?.()
    stopListening.current = null
    setRunning(false)
  }

  const start = async () => {
    setError('')
    unlockSpeech()
    try {
      const mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      const stopSegments = listen(mic, heard, {
        assistantSpeaking: () => Boolean(turn.current?.spoke),
        onBarge: (from) => interrupt(from),
      })
      stopListening.current = () => { stopSegments(); mic.getTracks().forEach((t) => t.stop()) }
      setRunning(true)
    } catch {
      setError("Impossible d'accéder au micro. Vérifiez les autorisations du navigateur.")
    }
  }

  const send = (e) => {
    e.preventDefault()
    if (!question.trim()) return
    unlockSpeech()
    respond([...messagesRef.current, { role: 'user', content: question.trim() }])
    setQuestion('')
  }

  return (
    <div className="space-y-4">
      <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
        Langue
        <select className={input} value={language} onChange={(e) => { setLanguage(e.target.value); languageRef.current = e.target.value }}>
          <option value="fr">Français</option>
          <option value="es">Espagnol</option>
          <option value="en">Anglais</option>
        </select>
      </label>

      <button onClick={running ? stop : start} disabled={!enabled}
        className={`w-full flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-bold disabled:opacity-50 ${running ? 'bg-red-600 text-white' : 'bg-primary-600 text-gray-900'}`}>
        {running ? <><Square className="w-4 h-4" />Arrêter</> : <><Mic className="w-4 h-4" />Parler</>}
      </button>

      {(running || status !== 'listening') && (
        <div className="flex items-center justify-between text-sm text-gray-500 dark:text-gray-400">
          <p className="flex items-center gap-2">
            {status === 'thinking' && <Loader2 className="w-4 h-4 animate-spin" />}
            {looking || STATUS[status]}
          </p>
          {status !== 'listening' && !running && (
            <button onClick={() => interrupt()} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
              <VolumeX className="w-4 h-4" />Couper
            </button>
          )}
        </div>
      )}

      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

      <div className="space-y-3" aria-live="polite">
        {!messages.length && <p className="text-sm text-gray-500 dark:text-gray-400">Essayez : « Qu’est-ce qu’on s’est dit avec Nathalie sur Sigma ? »</p>}
        {messages.map((m, i) => (
          <p key={i} className={m.role === 'user'
            ? 'ml-10 px-4 py-2 rounded-lg bg-primary-50 dark:bg-primary-900/20 text-gray-800 dark:text-gray-200'
            : 'mr-10 px-4 py-2 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-white whitespace-pre-wrap'}>
            {m.content}
          </p>
        ))}
        {delay != null && <p className="text-xs text-gray-500 dark:text-gray-400">Début de la réponse {delay.toFixed(1)} s après la fin de votre phrase</p>}
        <div ref={bottom} />
      </div>

      <form onSubmit={send}>
        <input className={input} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ou écrivez…" aria-label="Écrire à l’assistant" disabled={!enabled} />
      </form>
    </div>
  )
}

export default VoiceAssistant
