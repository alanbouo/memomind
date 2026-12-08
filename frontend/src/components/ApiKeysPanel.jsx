import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Copy, Check, KeyRound, Plus, Trash2 } from 'lucide-react';

const dateFr = (iso) => new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' });

// URL de l'API telle que la voit un programme extérieur (baseURL peut être relative : /api)
const apiUrl = () => new URL(api.defaults.baseURL || '/', window.location.origin).toString().replace(/\/$/, '');

const ApiKeysPanel = () => {
    const [keys, setKeys] = useState([]);
    const [loading, setLoading] = useState(true);
    const [name, setName] = useState('');
    const [organize, setOrganize] = useState(false);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [created, setCreated] = useState(null); // la clé en clair, montrée une seule fois
    const [copied, setCopied] = useState(null);
    const [toRevoke, setToRevoke] = useState(null);

    const load = async () => {
        try {
            setKeys((await api.get('/api-keys')).data);
        } catch {
            setError('Impossible de charger les clés');
        } finally {
            setLoading(false);
        }
    };
    useEffect(() => { load(); }, []);

    const create = async (e) => {
        e.preventDefault();
        if (!name.trim() || busy) return;
        setBusy(true);
        setError(null);
        try {
            const { data } = await api.post('/api-keys', { name: name.trim(), organize });
            setCreated(data);
            setName('');
            setOrganize(false);
            await load();
        } catch (err) {
            setError(err.response?.data?.detail || 'Impossible de créer la clé');
        } finally {
            setBusy(false);
        }
    };

    const revoke = async (id) => {
        setError(null);
        try {
            await api.delete(`/api-keys/${id}`);
            if (created?.id === id) setCreated(null);
            setToRevoke(null);
            await load();
        } catch {
            setError('Impossible de révoquer la clé');
        }
    };

    const copy = async (id, text) => {
        try {
            await navigator.clipboard.writeText(text);
            setCopied(id);
            setTimeout(() => setCopied(null), 2000);
        } catch {
            setError('Copie impossible : sélectionnez le texte à la main');
        }
    };

    const config = (key) => JSON.stringify({
        mcpServers: {
            memomind: {
                command: '/chemin/vers/.venv-mcp/bin/python',
                args: ['/chemin/vers/memomind/mcp_server/server.py'],
                env: { MEMOMIND_API_URL: apiUrl(), MEMOMIND_API_KEY: key },
            },
        },
    }, null, 2);

    const btn = 'inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600';

    return (
        <div className="space-y-6">
            <div>
                <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-1">Clés d’API</h3>
                <p className="text-sm text-gray-500 dark:text-gray-400">
                    Une clé permet à un script ou à un agent IA (via le serveur MCP) de <strong>lire</strong> vos
                    transcriptions et, si vous l’autorisez, de les organiser. Aucune clé ne peut supprimer. Gardez-la
                    secrète : toute personne qui la possède peut lire vos enregistrements.
                </p>
            </div>

            {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

            {created && (
                <div className="p-4 rounded-lg border border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-900/20 space-y-3">
                    <p className="text-sm font-medium text-amber-800 dark:text-amber-300">
                        Clé « {created.name} » créée. Copiez-la maintenant : elle ne sera plus jamais affichée.
                    </p>
                    <div className="flex gap-2">
                        <code className="flex-1 min-w-0 break-all p-2 rounded bg-white dark:bg-gray-900 text-sm text-gray-900 dark:text-gray-100">{created.key}</code>
                        <button onClick={() => copy('key', created.key)} className={btn}>
                            {copied === 'key' ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                            Copier
                        </button>
                    </div>
                    <details>
                        <summary className="text-sm cursor-pointer text-gray-700 dark:text-gray-300">Configuration du serveur MCP</summary>
                        <p className="text-xs text-gray-500 dark:text-gray-400 my-2">
                            À coller dans la configuration de votre client MCP (adaptez les chemins). Mise en place : API_KEYS.md.
                        </p>
                        <pre className="p-2 rounded bg-white dark:bg-gray-900 text-xs overflow-x-auto text-gray-900 dark:text-gray-100">{config(created.key)}</pre>
                        <button onClick={() => copy('config', config(created.key))} className={btn + ' mt-2'}>
                            {copied === 'config' ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                            Copier la configuration
                        </button>
                    </details>
                    <button onClick={() => setCreated(null)} className="text-sm underline text-gray-600 dark:text-gray-400">
                        J’ai copié la clé
                    </button>
                </div>
            )}

            <form onSubmit={create} className="space-y-3">
                <div className="flex gap-2">
                <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    maxLength={60}
                    placeholder="Nom de la clé (ex. Mon agent)"
                    aria-label="Nom de la clé"
                    className="flex-1 p-2 border border-gray-300 dark:border-gray-600 rounded-md bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-transparent"
                />
                <button type="submit" disabled={!name.trim() || busy} className="inline-flex items-center gap-2 px-4 py-2 bg-primary-600 text-gray-900 rounded-lg hover:bg-primary-700 disabled:opacity-50">
                    <Plus className="w-4 h-4" />
                    Créer
                </button>
                </div>
                <label className="flex items-start gap-3 cursor-pointer">
                    <input
                        type="checkbox"
                        checked={organize}
                        onChange={(e) => setOrganize(e.target.checked)}
                        className="mt-1 h-4 w-4 rounded border-gray-300 focus:ring-primary-500"
                    />
                    <span className="text-sm text-gray-700 dark:text-gray-300">
                        Autoriser à organiser
                        <span className="block text-xs text-gray-500 dark:text-gray-400">
                            Renommer, taguer, nommer les interlocuteurs, modifier le résumé, épingler, archiver.
                        </span>
                    </span>
                </label>
            </form>

            {loading ? null : keys.length === 0 ? (
                <p className="text-sm text-gray-500 dark:text-gray-400">Aucune clé pour le moment.</p>
            ) : (
                <ul className="divide-y divide-gray-200 dark:divide-gray-700 border border-gray-200 dark:border-gray-700 rounded-lg">
                    {keys.map((k) => (
                        <li key={k.id} className="flex items-center gap-3 p-3">
                            <KeyRound className="w-4 h-4 shrink-0 text-gray-400" />
                            <div className="flex-1 min-w-0">
                                <p className="font-medium text-gray-900 dark:text-white truncate">{k.name}</p>
                                <p className="text-xs text-gray-500 dark:text-gray-400">
                                    <code>{k.prefix}…</code> · {k.organize ? 'lecture et organisation' : 'lecture'} · créée le {dateFr(k.created_at)} · {k.last_used_at ? `utilisée le ${dateFr(k.last_used_at)}` : 'jamais utilisée'}
                                </p>
                            </div>
                            {toRevoke === k.id ? (
                                <span className="flex items-center gap-2 text-sm">
                                    <button onClick={() => revoke(k.id)} className="px-3 py-1 bg-red-600 text-white rounded-lg hover:bg-red-700">Révoquer</button>
                                    <button onClick={() => setToRevoke(null)} className="text-gray-600 dark:text-gray-400 underline">Annuler</button>
                                </span>
                            ) : (
                                <button onClick={() => setToRevoke(k.id)} aria-label={`Révoquer ${k.name}`} className="p-2 text-gray-500 hover:text-red-600 dark:hover:text-red-400">
                                    <Trash2 className="w-4 h-4" />
                                </button>
                            )}
                        </li>
                    ))}
                </ul>
            )}
        </div>
    );
};

export default ApiKeysPanel;
