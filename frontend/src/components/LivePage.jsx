import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import api from '../services/api'
import LiveAssistant from './LiveAssistant'
import VoiceAssistant from './VoiceAssistant'

const MODES = [['talk', 'Je lui parle'], ['follow', 'Il m’accompagne']]

function LivePage() {
  const [enabled, setEnabled] = useState(null)
  const [voices, setVoices] = useState([]) // languages the server speaks
  const [mode, setMode] = useState(() => localStorage.getItem('live_mode') || 'talk')

  useEffect(() => {
    api.get('/live')
      .then((r) => { setEnabled(r.data.enabled); setVoices(r.data.voices || []) })
      .catch(() => setEnabled(false))
  }, [])

  const choose = (value) => {
    setMode(value)
    localStorage.setItem('live_mode', value)
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 p-4 sm:p-6">
      <div className="max-w-2xl mx-auto space-y-4">
        <div className="flex items-center justify-between">
          <Link to="/" className="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400 hover:underline"><ArrowLeft className="w-4 h-4" />MemoMind</Link>
          <p className="label-bracket">assistant en direct · prototype</p>
        </div>

        <div className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-gray-100 dark:bg-gray-800" role="tablist">
          {MODES.map(([value, label]) => (
            <button key={value} role="tab" aria-selected={mode === value} onClick={() => choose(value)}
              className={`py-2 rounded-md text-sm font-medium ${mode === value ? 'bg-white dark:bg-gray-700 text-gray-900 dark:text-white shadow-sm' : 'text-gray-600 dark:text-gray-400'}`}>
              {label}
            </button>
          ))}
        </div>

        {enabled === false && <p className="text-sm text-red-600 dark:text-red-400">L’assistant en direct n’est pas activé pour ce compte.</p>}

        {mode === 'talk' ? <VoiceAssistant enabled={enabled} voices={voices} /> : <LiveAssistant enabled={enabled} />}
      </div>
    </div>
  )
}

export default LivePage
