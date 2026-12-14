import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import api from '../services/api'
import LiveAssistant from './LiveAssistant'

function LivePage() {
  const [enabled, setEnabled] = useState(null)

  useEffect(() => {
    api.get('/live').then((r) => setEnabled(r.data.enabled)).catch(() => setEnabled(false))
  }, [])

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 p-4 sm:p-6">
      <div className="max-w-2xl mx-auto space-y-4">
        <div className="flex items-center justify-between">
          <Link to="/" className="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400 hover:underline"><ArrowLeft className="w-4 h-4" />MemoMind</Link>
          <p className="label-bracket">assistant en direct · prototype</p>
        </div>

        {enabled === false && <p className="text-sm text-red-600 dark:text-red-400">L’assistant en direct n’est pas activé pour ce compte.</p>}

        <LiveAssistant enabled={enabled} />
      </div>
    </div>
  )
}

export default LivePage
