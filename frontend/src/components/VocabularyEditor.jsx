import { useState } from 'react'
import { X } from 'lucide-react'

const MAX_WORDS = 50

// The names and terms given as hints to the transcription.
function VocabularyEditor({ words, onChange, labelClass, descClass }) {
  const [value, setValue] = useState('')

  const add = () => {
    const word = value.trim()
    setValue('')
    if (!word || words.some((w) => w.toLowerCase() === word.toLowerCase())) return
    onChange([word, ...words].slice(0, MAX_WORDS))
  }

  return (
    <div>
      <span className={labelClass}>Mon vocabulaire ({words.length} / {MAX_WORDS})</span>
      <span className={descClass}>Noms et termes techniques que la transcription doit reconnaître. Les corrections que vous acceptez s’ajoutent ici.</span>
      <div className="flex flex-wrap gap-2 mt-2">
        {words.map((w) => (
          <span key={w} className="inline-flex items-center gap-1 pl-3 pr-1.5 py-1 rounded-full border border-gray-200 dark:border-gray-600 text-sm text-gray-800 dark:text-gray-200">
            {w}
            <button type="button" onClick={() => onChange(words.filter((x) => x !== w))} aria-label={`Retirer ${w}`} className="p-0.5 text-gray-400 hover:text-red-600">
              <X className="w-3.5 h-3.5" />
            </button>
          </span>
        ))}
      </div>
      <input
        type="text"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } }}
        onBlur={add}
        maxLength={40}
        placeholder="Ajouter un mot, puis Entrée"
        aria-label="Ajouter un mot au vocabulaire"
        className="mt-2 w-full px-3 py-2 rounded-lg text-sm border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-gray-900 dark:text-white"
      />
    </div>
  )
}

export default VocabularyEditor
