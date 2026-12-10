import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import api from '../services/api'

const secondary = 'px-3 py-1.5 rounded-lg text-sm font-medium bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50'
const input = 'px-3 py-1.5 rounded-lg text-sm border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-white'

// Words the transcription probably got wrong, one at a time. Mount it with
// key={transcriptId} so nothing leaks from one transcript to another.
function CorrectionsCard({ transcriptId, onTextChanged }) {
  const [items, setItems] = useState([])
  const [skipped, setSkipped] = useState([])
  const [done, setDone] = useState(null) // what the last click did, with an undo
  const [mode, setMode] = useState(null) // null | 'other' (type the right word) | 'manual' (also type the wrong one)
  const [wrong, setWrong] = useState('')
  const [right, setRight] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const url = `/transcripts/${transcriptId}/corrections`

  useEffect(() => {
    let mounted = true
    api.get(url).then((r) => mounted && setItems(r.data.corrections)).catch(() => {})
    return () => { mounted = false }
  }, [url])

  const queue = items.filter((c) => !skipped.includes(c.heard))
  const current = queue[0]

  const reset = () => {
    setMode(null)
    setWrong('')
    setRight('')
  }

  const answer = async (heard, replacement) => {
    setBusy(true)
    setError('')
    try {
      const { data } = await api.post(url, { heard, replacement })
      setItems(data.corrections)
      setDone(data.replaced ? { text: `« ${heard} » → « ${replacement} » : ${data.replaced} remplacement${data.replaced > 1 ? 's' : ''}`, remembered: data.remembered } : null)
      reset()
      if (data.replaced) onTextChanged()
    } catch (e) {
      setError(e.response?.status === 404 ? 'Ce mot ne figure pas dans la transcription.' : 'La correction a échoué.')
    } finally {
      setBusy(false)
    }
  }

  const undo = async () => {
    setBusy(true)
    setError('')
    try {
      const { data } = await api.post(`${url}/undo`)
      setItems(data.corrections)
      setDone(null)
      onTextChanged()
    } catch {
      setError("L'annulation a échoué.")
    } finally {
      setBusy(false)
    }
  }

  const submit = (e) => {
    e.preventDefault()
    const heard = mode === 'manual' ? wrong.trim() : current.heard
    if (heard && right.trim()) answer(heard, right.trim())
  }

  const form = (
    <form onSubmit={submit} className="flex flex-wrap items-center gap-2 mt-3">
      {mode === 'manual' && <input className={input} value={wrong} onChange={(e) => setWrong(e.target.value)} placeholder="Mot mal transcrit" aria-label="Mot mal transcrit" autoFocus />}
      <input className={input} value={right} onChange={(e) => setRight(e.target.value)} placeholder="Ce qui a été dit" aria-label="Ce qui a été dit" autoFocus={mode === 'other'} />
      <button type="submit" disabled={busy || !right.trim() || (mode === 'manual' && !wrong.trim())} className="px-3 py-1.5 rounded-lg text-sm font-medium bg-primary-600 text-gray-900 disabled:opacity-50">Corriger</button>
      <button type="button" onClick={reset} className={secondary}>Annuler</button>
    </form>
  )

  const feedback = (
    <>
      {done && (
        <p className="text-xs text-gray-600 dark:text-gray-400 mt-2">
          {done.text}{done.remembered && ` · « ${done.remembered} » ajouté à votre vocabulaire`}{' · '}
          <button onClick={undo} disabled={busy} className="underline font-medium">Annuler</button>
        </p>
      )}
      {error && <p className="text-xs text-red-600 dark:text-red-400 mt-2">{error}</p>}
    </>
  )

  if (!current) {
    return (
      <div>
        {mode === 'manual' ? form : (
          <button onClick={() => setMode('manual')} className="text-xs font-medium text-primary-800 dark:text-primary-400 hover:underline">Corriger un mot…</button>
        )}
        {feedback}
      </div>
    )
  }

  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-lg border-2 border-primary-500">
      <div className="flex items-center justify-between mb-2">
        <p className="label-bracket">{queue.length > 1 ? `${queue.length} mots à vérifier` : '1 mot à vérifier'}</p>
        {busy && <Loader2 className="w-4 h-4 animate-spin text-primary-600" />}
      </div>
      <p className="text-gray-700 dark:text-gray-300 leading-relaxed">
        {current.before}<mark className="bg-primary-200 dark:bg-primary-600/40 text-gray-900 dark:text-white rounded px-1 font-medium">{current.match}</mark>{current.after}
      </p>
      {current.count > 1 && <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">{current.count} occurrences</p>}
      {mode ? form : (
        <div className="flex flex-wrap items-center gap-2 mt-3">
          <button onClick={() => answer(current.heard, current.suggestion)} disabled={busy} className="px-3 py-1.5 rounded-lg text-sm font-bold bg-primary-600 text-gray-900 disabled:opacity-50">{current.suggestion}</button>
          <button onClick={() => answer(current.heard, null)} disabled={busy} className={secondary}>C’est correct</button>
          <button onClick={() => setMode('other')} disabled={busy} className={secondary}>Autre…</button>
          <button onClick={() => setSkipped([...skipped, current.heard])} className="px-2 py-1.5 text-sm text-gray-500 dark:text-gray-400 hover:underline">Passer</button>
        </div>
      )}
      {feedback}
    </div>
  )
}

export default CorrectionsCard
