import { useEffect, useState } from 'react'
import { api } from '../services/api'

let request = null

// True when the API transcribes on our own server. The texts that promise it are
// shown only then, so the site never says more than what actually runs.
export function useLocalTranscription() {
  const [local, setLocal] = useState(false)
  useEffect(() => {
    request ||= api.get('/features').then((r) => r.data.local_transcription === true)
    let mounted = true
    request.then((value) => mounted && setLocal(value)).catch(() => { request = null })
    return () => { mounted = false }
  }, [])
  return local
}
