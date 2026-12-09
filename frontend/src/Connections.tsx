import { useEffect, useState } from 'react'
import { CheckCircle2, CircleAlert, Loader2, Plus, PlugZap, Save, X } from 'lucide-react'
import { api, contentLangs, guessLibLang, langName, type ContentLang, type Lang } from './api'
import { Button } from './ui'
import { t } from './i18n'
import { FolderForm } from './Folders'
import { SourceOrderForm } from './SourceOrder'

export interface CfgField { name: string; kind: string; group: string; source: 'db' | 'env' | 'default'; value: string; set?: boolean }
export interface CfgView { fields: Record<string, CfgField>; langs: Lang[]; speech: boolean; plugins: string[]; sources: { key: string; name: string; active: boolean }[] }
interface Library { id: string; name: string; folders: string[] }
interface TestResult { ok: boolean; text: string; libraries?: Library[]; indexers?: Indexer[] }

/** Einstellung der Hauptbibliothek einer Sprache («ABS_LIBRARY_DE») */
const libKey = (lang: Lang) => `ABS_LIBRARY_${lang.toUpperCase()}`
interface Indexer { id: number; name: string; protocol: string | null; enabled: boolean }

type Def = { name: string; label: string; hint?: string; type?: 'text' | 'password' | 'checkbox' | 'select' | 'library' | 'libs' | 'newznab'; options?: { value: string; label: string }[]; when?: (v: Record<string, string>) => boolean }

const uc = (v: Record<string, string>) => (v.USENET_CLIENT || 'sabnzbd').toLowerCase()
const tc = (v: Record<string, string>) => (v.TORRENT_CLIENT || 'qbittorrent').toLowerCase()
const debrid = (v: Record<string, string>) => ['realdebrid', 'torbox'].includes(tc(v))
export interface Group { key: string; title: string; text: string; test?: string; fields: Def[]; optional?: boolean; libraries?: boolean; later?: boolean }

// Audible-Stores wie in Audiobookshelf; ASINs gelten je Store
const REGIONS = [['us', 'audible.com'], ['uk', 'audible.co.uk'], ['ca', 'audible.ca'], ['au', 'audible.com.au'], ['de', 'audible.de'],
  ['fr', 'audible.fr'], ['it', 'audible.it'], ['es', 'audible.es'], ['in', 'audible.in'], ['jp', 'audible.co.jp']].map(([value, label]) => ({ value, label }))

/** Je Inhaltssprache: Hauptbibliothek, ihr Ordner und ihr Audible-Store; die Sprachen meldet der Server */
const langFields = (langs: ContentLang[]): Def[] => [
  ...langs.map((l): Def => ({ name: libKey(l.code), label: t('Bibliothek {{v0}}', { v0: langName(l.code) }), type: 'library' })),
  ...langs.map((l): Def => ({ name: `LIBRARY_${l.code.toUpperCase()}_ROOT`, label: t('Ordner der Bibliothek {{v0}}', { v0: langName(l.code) }),
    hint: t('Pfad in ABW, auf denselben Ordner wie in Audiobookshelf eingebunden'), when: v => !!v[libKey(l.code)] })),
  ...langs.map((l): Def => ({ name: `AUDIBLE_REGION_${l.code.toUpperCase()}`, label: t('Audible-Store der Bibliothek {{v0}}', { v0: langName(l.code) }),
    type: 'select', options: REGIONS, hint: t('Derselbe Store wie beim Match in Audiobookshelf'), when: v => !!v[libKey(l.code)] })),
]
/** Felder eines Abschnitts; bei den Bibliotheken zuerst die Felder je Sprache */
export const groupFields = (g: Group): Def[] => g.libraries ? [...langFields(contentLangs()), ...g.fields] : g.fields

/** Verbindungen in der Reihenfolge des Wizards. Ordner sind immer Pfade aus Sicht von ABW (im Container). */
export const GROUPS: Group[] = [
  {
    key: 'abs', title: t('Audiobookshelf'), test: 'abs', text: t('Pflicht. ABW liest Bestand, Benutzer und Hörfortschritt aus Audiobookshelf und legt neue Bücher dort ab. Zuerst nur Adresse und Schlüssel: testen, speichern, die Bibliotheken wählst du im nächsten Schritt.'),
    fields: [
      { name: 'ABS_URL', label: t('Adresse'), hint: t('z. B. http://audiobookshelf:80') },
      { name: 'ABS_API_KEY', label: t('API-Schlüssel'), type: 'password', hint: t('Audiobookshelf: Einstellungen, API-Schlüssel') },
      { name: 'ABS_PUBLIC_URL', label: t('Adresse für Links (optional)'), hint: t('Wie du Audiobookshelf im Browser öffnest') },
    ],
  },
  {
    key: 'library', title: t('Bibliotheken'), test: 'abs', libraries: true, text: t('Wähle die Hörbuch-Bibliotheken aus Audiobookshelf, je eine pro Sprache. Eine Sprache, die du nicht hast, lässt du auf «keine». Die Ordner braucht ABW nur, wenn es Bücher selbst ablegen soll.'),
    fields: [
      { name: 'ABS_LIBRARIES_MORE', label: t('Weitere Bibliotheken'), type: 'libs', hint: t('Weitere Hörbuch-Bibliotheken derselben Sprachen, etwa getrennt nach Genre oder für andere Personen. ABW liest den Bestand aus allen. Fehlende Bände landen in der Bibliothek, in der die Serie schon liegt. Benutzer mit verknüpftem Audiobookshelf-Konto sehen in ABW nur die Bibliotheken, die sie dort sehen.') },
      { name: 'LIBRARY_TRASH', label: t('Papierkorb'), hint: t('Für ersetzte und umgewandelte Bücher. Bibliotheken auf einem anderen Laufwerk nutzen stattdessen einen eigenen Ordner .abw-trash.') },
      { name: 'IMPORT_ENABLED', label: t('ABW darf Bücher in die Bibliothek legen'), type: 'checkbox' },
      { name: 'IMPORT_HARDLINK', label: t('Hardlinks statt Kopien, wenn Downloads und Bibliothek auf derselben Platte liegen'), type: 'checkbox' },
    ],
  },
  {
    key: 'folders', title: t('Ordnerstruktur'), text: '',
    fields: [{ name: 'FOLDER_SERIES', label: t('Bände einer Serie') }, { name: 'FOLDER_SINGLE', label: t('Einzelbücher') }],
  },
  {
    key: 'prowlarr', title: t('Prowlarr'), test: 'prowlarr', optional: true, text: t('Suche nach Hörbüchern und E-Books. Usenet-Indexer laden über SABnzbd, Torrent-Indexer über qBittorrent.'),
    fields: [
      { name: 'PROWLARR_URL', label: t('Adresse'), hint: t('z. B. http://prowlarr:9696') },
      { name: 'PROWLARR_API_KEY', label: t('API-Schlüssel'), type: 'password' },
      { name: 'USENET_INDEXER_IDS', label: t('Usenet-Indexer (IDs)'), hint: t('Nach dem Test auswählen oder Zahlen mit Komma') },
      { name: 'TORRENT_INDEXER_IDS', label: t('Torrent-Indexer für Hörbücher (IDs)') },
      { name: 'EBOOK_TORRENT_INDEXER_IDS', label: t('Torrent-Indexer für E-Books (IDs)') },
    ],
  },
  {
    key: 'newznab', title: t('Newznab-Indexer'), test: 'newznab', optional: true, text: t('Usenet-Indexer direkt eintragen, ohne Prowlarr. Adresse und API-Schlüssel stehen im Profil beim Indexer. Geht auch zusammen mit Prowlarr.'),
    fields: [{ name: 'NEWZNAB_INDEXERS', label: t('Indexer'), type: 'newznab' }],
  },
  {
    key: 'sabnzbd', title: t('Usenet-Download'), test: 'sabnzbd', optional: true, text: t('Download aus dem Usenet mit SABnzbd oder NZBGet. Programme mit der Schnittstelle von SABnzbd gehen auch.'),
    fields: [
      { name: 'USENET_CLIENT', label: t('Programm'), type: 'select', options: [{ value: 'sabnzbd', label: 'SABnzbd' }, { value: 'nzbget', label: 'NZBGet' }] },
      { name: 'SAB_URL', label: t('Adresse'), hint: t('z. B. http://sabnzbd:8080 oder http://nzbget:6789') },
      { name: 'SABNZBD_API_KEY', label: t('API-Schlüssel'), type: 'password', when: v => uc(v) === 'sabnzbd' },
      { name: 'NZBGET_USERNAME', label: t('Benutzer'), type: 'password', when: v => uc(v) === 'nzbget' },
      { name: 'NZBGET_PASSWORD', label: t('Passwort'), type: 'password', when: v => uc(v) === 'nzbget' },
      { name: 'SAB_CATEGORY', label: t('Kategorie') },
      { name: 'USENET_COMPLETE_ROOT', label: t('Ordner der fertigen Downloads'), hint: t('Pfad in ABW') },
    ],
  },
  {
    key: 'qbit', title: t('Torrent-Download'), test: 'qbit', optional: true, text: t('Download über Torrent, in einen eigenen Ordner. Bei Real-Debrid und TorBox lädt der Dienst, ABW holt danach die Dateien in den Ordner der fertigen Torrents.'),
    fields: [
      { name: 'TORRENT_CLIENT', label: t('Programm oder Dienst'), type: 'select', options: [
        { value: 'qbittorrent', label: 'qBittorrent' }, { value: 'transmission', label: 'Transmission' }, { value: 'deluge', label: 'Deluge' },
        { value: 'realdebrid', label: 'Real-Debrid' }, { value: 'torbox', label: 'TorBox' }] },
      { name: 'QBIT_URL', label: t('Adresse'), hint: t('z. B. http://qbittorrent:8080, http://transmission:9091 oder http://deluge:8112'), when: v => !debrid(v) },
      { name: 'QBIT_USERNAME', label: t('Benutzer'), type: 'password', when: v => ['qbittorrent', 'transmission'].includes(tc(v)) },
      { name: 'QBIT_PASSWORD', label: t('Passwort'), type: 'password', when: v => !debrid(v) },
      { name: 'DEBRID_API_KEY', label: t('API-Schlüssel des Dienstes'), type: 'password', when: debrid },
      { name: 'QBIT_CATEGORY', label: t('Kategorie'), when: v => tc(v) === 'qbittorrent' },
      { name: 'QBIT_SAVE_ROOT', label: t('Speicherordner aus Sicht des Download-Programms'), when: v => !debrid(v) },
      { name: 'TORRENT_COMPLETE_ROOT', label: t('Ordner der fertigen Torrents aus Sicht von ABW') },
      { name: 'TORRENT_SEED', label: t('Fertige Torrents weiter seeden (private Tracker). Torrent und Ordner entfernt dann das Download-Programm'), type: 'checkbox', when: v => !debrid(v) },
    ],
  },
  {
    // nicht im Wizard: erst sinnvoll, wenn mehrere Quellen eingerichtet sind
    key: 'sources', title: t('Reihenfolge der Quellen'), text: '', later: true, fields: [{ name: 'SOURCE_ORDER', label: '' }],
  },
  {
    key: 'notify', title: t('Meldungen'), test: 'notify', optional: true, text: t('Meldungen über ntfy und/oder einen Webhook (Discord, Slack, Teams oder eigener Empfänger mit JSON). Push im Browser geht auch ohne. Der Test schickt eine Testmeldung an den Webhook.'),
    fields: [
      { name: 'NTFY_URL', label: 'ntfy-Adresse' },
      { name: 'NTFY_TOPIC', label: t('Thema') },
      { name: 'NTFY_TOKEN', label: t('Zugangsschlüssel'), type: 'password' },
      { name: 'WEBHOOK_URL', label: t('Webhook-Adresse'), type: 'password', hint: t('z. B. https://discord.com/api/webhooks/…') },
      { name: 'PUBLIC_URL', label: t('Adresse von ABW für Links in Meldungen') },
    ],
  },
  {
    key: 'catalogs', title: t('Weitere Kataloge'), test: 'catalogs', optional: true, later: true,
    text: t('Für Bände, die Audible nicht führt: Manche Verlage verkaufen neue Bände nur im eigenen Shop. ABW fragt diese Kataloge einmal pro Woche je Serie und nimmt fehlende Bände auf. Hardcover kennt auch E-Books und meldet so früh, dass ein Band kommt.'),
    fields: [
      { name: 'FALLBACK_GUILD', label: t('Audiobook Guild (nur Englisch)'), type: 'checkbox' },
      { name: 'FALLBACK_AUDIOSILO', label: t('AudioSilo (offener Katalog)'), type: 'checkbox' },
      { name: 'HARDCOVER_TOKEN', label: t('Hardcover-API-Schlüssel'), type: 'password', hint: t('Kostenlos unter hardcover.app › Account › API. Leer = Hardcover aus') },
    ],
  },
  {
    key: 'extra', title: t('Weiteres'), test: 'extra', optional: true, text: t('FlareSolverr für Genres von Goodreads und für Erweiterungen.'),
    fields: [
      { name: 'FLARESOLVERR_URL', label: t('FlareSolverr-Adresse'), hint: t('z. B. http://flaresolverr:8191/v1') },
      { name: 'WHISPER_MODEL', label: t('Whisper-Modell'), hint: t('Nur im Image mit Spracherkennung') },
    ],
  },
]

const input = 'h-10 w-full rounded-lg border border-line bg-bg px-3 text-sm'

interface MoreLib { id: string; lang: Lang; root: string; trash?: string }
const parseMore = (v: string): MoreLib[] => { try { const r = JSON.parse(v || '[]'); return Array.isArray(r) ? r : [] } catch { return [] } }

/** Weitere Bibliotheken: je Zeile Bibliothek, Sprache, Ordner und (freiwillig) Papierkorb aus Sicht von ABW. Gespeichert als JSON. */
function MoreLibraries({ value, onChange, libs, taken, label, hint }: { value: string; onChange: (v: string) => void; libs: Library[]; taken: string[]; label: string; hint?: string }) {
  const rows = parseMore(value)
  const put = (next: MoreLib[]) => onChange(next.length ? JSON.stringify(next) : '')
  const edit = (i: number, patch: Partial<MoreLib>) => put(rows.map((r, j) => j === i ? { ...r, ...patch } : r))
  const free = libs.filter(l => !taken.includes(l.id) && !rows.some(r => r.id === l.id))
  return (
    <div className="md:col-span-2">
      <p className="mb-1 text-sm font-semibold">{label}</p>
      {hint && <p className="mb-2 text-xs text-muted">{hint}</p>}
      <div className="space-y-2">
        {rows.map((r, i) => {
          const lib = libs.find(l => l.id === r.id)
          return (
            <div key={i} className="grid grid-cols-[1fr_auto] gap-2 rounded-lg border border-line p-2 sm:grid-cols-[minmax(0,1fr)_7rem_minmax(0,1fr)_auto]">
              <select aria-label={t('Bibliothek')} className={`${input} col-span-1`} value={r.id} onChange={e => edit(i, { id: e.target.value })}>
                {!lib && <option value={r.id}>{r.id}</option>}
                {[...(lib ? [lib] : []), ...free].map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
              <button type="button" onClick={() => put(rows.filter((_, j) => j !== i))} aria-label={t('Entfernen')} className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-muted hover:text-bad sm:order-last"><X size={16} aria-hidden /></button>
              <select aria-label={t('Sprache')} className={input} value={r.lang} onChange={e => edit(i, { lang: e.target.value as MoreLib['lang'] })}>
                {contentLangs().map(l => <option key={l.code} value={l.code}>{langName(l.code)}</option>)}
              </select>
              <input aria-label={t('Ordner in ABW')} placeholder={t('Ordner in ABW, z. B. /library-root/litrpg')} className={`${input} col-span-2 sm:col-span-1`} value={r.root} onChange={e => edit(i, { root: e.target.value })} />
              <input aria-label={t('Papierkorb (optional)')} placeholder={t('Papierkorb (optional), leer = automatisch')} title={t('Muss auf demselben Laufwerk wie die Bibliothek liegen, sonst nutzt ABW .abw-trash in der Bibliothek')} className={`${input} col-span-2 sm:order-last sm:col-span-4`} value={r.trash ?? ''} onChange={e => edit(i, { trash: e.target.value || undefined })} />
            </div>
          )
        })}
      </div>
      {free.length > 0 && (
        <button type="button" onClick={() => put([...rows, { id: free[0].id, lang: guessLibLang(free[0].name), root: '' }])}
          className="mt-2 inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-line px-3 text-xs font-semibold hover:border-accent hover:text-accent">
          <Plus size={14} aria-hidden />{t('Bibliothek hinzufügen')}
        </button>
      )}
    </div>
  )
}
interface NzbIndexer { name: string; url: string; key: string; key_set?: boolean; cats: string }

/** Newznab-Indexer: je Zeile Name, Adresse, API-Schlüssel und (freiwillig) Kategorien. Gespeichert als JSON; der Server
 *  schickt Schlüssel nie mit, ein leerer Schlüssel behält den gespeicherten. */
function NewznabIndexers({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const rows = parseMore(value) as unknown as NzbIndexer[]
  const put = (next: NzbIndexer[]) => onChange(next.length ? JSON.stringify(next) : '')
  const edit = (i: number, patch: Partial<NzbIndexer>) => put(rows.map((r, j) => j === i ? { ...r, ...patch } : r))
  return (
    <div className="md:col-span-2">
      <div className="space-y-2">
        {rows.map((r, i) => (
          <div key={i} className="grid grid-cols-[1fr_auto] gap-2 rounded-lg border border-line p-2 sm:grid-cols-[minmax(0,10rem)_minmax(0,1fr)_auto]">
            <input aria-label={t('Name')} placeholder={t('Name, z. B. NZBgeek')} className={input} value={r.name} onChange={e => edit(i, { name: e.target.value })} />
            <button type="button" onClick={() => put(rows.filter((_, j) => j !== i))} aria-label={t('Entfernen')} className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-muted hover:text-bad sm:order-last"><X size={16} aria-hidden /></button>
            <input aria-label={t('Adresse')} placeholder={t('Adresse, z. B. https://api.nzbgeek.info')} className={`${input} col-span-2 sm:col-span-1`} value={r.url} onChange={e => edit(i, { url: e.target.value })} />
            <input aria-label={t('API-Schlüssel')} type="password" autoComplete="off" placeholder={r.key_set ? t('gesetzt, leer lassen zum Behalten') : t('API-Schlüssel')}
              className={`${input} col-span-2 sm:order-last sm:col-span-2`} value={r.key} onChange={e => edit(i, { key: e.target.value })} />
            <input aria-label={t('Kategorien (optional)')} placeholder={t('Kategorien (optional)')} title={t('Leer = 3030, 3050, 3060. Nur für Hörbücher; E-Books sucht ABW immer in 7020')}
              className={`${input} col-span-2 sm:order-last sm:col-span-1`} value={r.cats} onChange={e => edit(i, { cats: e.target.value })} />
          </div>
        ))}
      </div>
      <button type="button" onClick={() => put([...rows, { name: '', url: '', key: '', cats: '' }])}
        className="mt-2 inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-line px-3 text-xs font-semibold hover:border-accent hover:text-accent">
        <Plus size={14} aria-hidden />{t('Indexer hinzufügen')}
      </button>
    </div>
  )
}
const isPath = (name: string) => /^LIBRARY_[A-Z]+_ROOT$/.test(name) || ['LIBRARY_TRASH', 'USENET_COMPLETE_ROOT', 'TORRENT_COMPLETE_ROOT'].includes(name)

type FormProps = { group: Group; cfg: CfgView; onSaved: (c: CfgView) => void; saveLabel?: string }

/** Ein Abschnitt Verbindungen; Ordnerstruktur und Reihenfolge der Quellen haben eigene Formulare. */
export function GroupForm(props: FormProps) {
  if (props.group.key === 'folders') return <FolderForm cfg={props.cfg} onSaved={props.onSaved} saveLabel={props.saveLabel} />
  if (props.group.key === 'sources') return <SourceOrderForm cfg={props.cfg} onSaved={props.onSaved} saveLabel={props.saveLabel} />
  return <ServiceForm {...props} />
}

/** Felder, Test, Speichern. onSaved bekommt den neuen Stand. */
function ServiceForm({ group, cfg, onSaved, saveLabel = t('Speichern') }: FormProps) {
  const fields = groupFields(group)
  const start = Object.fromEntries(fields.map(f => [f.name, cfg.fields[f.name]?.value ?? '']))
  const [vals, setVals] = useState<Record<string, string>>(start)
  const [busy, setBusy] = useState<string | null>(null)
  const [result, setResult] = useState<TestResult | null>(null)
  const [paths, setPaths] = useState<Record<string, TestResult>>({})
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const set = (k: string, v: string) => setVals(o => ({ ...o, [k]: v }))
  const ids = (k: string) => new Set((vals[k] ?? '').split(',').map(x => x.trim()).filter(Boolean))
  const toggle = (k: string, id: number) => { const s = ids(k); if (s.has(String(id))) s.delete(String(id)); else s.add(String(id)); set(k, [...s].join(',')) }

  const test = async () => {
    setBusy('test'); setMsg(null)
    try {
      setResult(await api<TestResult>('/config/test', { method: 'POST', body: JSON.stringify({ service: group.test, values: vals }) }))
      for (const f of fields.filter(f => isPath(f.name) && vals[f.name] && (!f.when || f.when(vals)))) {
        const r = await api<TestResult>('/config/test', { method: 'POST', body: JSON.stringify({ service: 'path:' + f.name, values: vals }) })
        setPaths(p => ({ ...p, [f.name]: r }))
      }
    } catch (e) { setResult({ ok: false, text: (e as Error).message }) } finally { setBusy(null) }
  }
  // Bibliotheken gleich beim Öffnen laden, mit dem gespeicherten Zugang; IDs muss niemand kennen
  useEffect(() => {
    if (!group.libraries) return
    let live = true
    api<TestResult>('/config/test', { method: 'POST', body: JSON.stringify({ service: 'abs', values: {} }) }).then(r => {
      if (!live) return
      setResult(r)
      const libs = r.libraries ?? []
      // Erste Wahl, wenn noch keine Bibliothek gesetzt ist und Audiobookshelf genau eine hat: Sprache nach ihrem Namen
      if (libs.length === 1) setVals(v => contentLangs().some(l => v[libKey(l.code)]) ? v : { ...v, [libKey(guessLibLang(libs[0].name))]: libs[0].id })
    }).catch(e => live && setResult({ ok: false, text: (e as Error).message }))
    return () => { live = false }
  }, [group.libraries])
  const save = async () => {
    setBusy('save'); setMsg(null)
    try {
      const c = await api<CfgView>('/config', { method: 'PUT', body: JSON.stringify({ values: vals }) })
      setMsg({ ok: true, text: t('Gespeichert') }); onSaved(c)
      setVals(v => Object.fromEntries(Object.entries(v).map(([k, x]) => [k, c.fields[k]?.kind === 'secret' ? '' : c.fields[k]?.kind === 'newznab' ? c.fields[k].value : x])))
    } catch (e) { setMsg({ ok: false, text: (e as Error).message }) } finally { setBusy(null) }
  }

  return (
    <div className="rounded-xl border border-line bg-surface p-4">
      <p className="mb-4 text-sm text-muted">{group.text}</p>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {fields.filter(f => !f.when || f.when(vals)).map(f => {
          const meta = cfg.fields[f.name]
          const id = `cfg-${f.name}`
          if (f.type === 'select') return (
            <div key={f.name}>
              <label htmlFor={id} className="mb-1 block text-sm font-semibold">{f.label}</label>
              <select id={id} className={input} value={(vals[f.name] || f.options?.[0]?.value) ?? ''} onChange={e => set(f.name, e.target.value)}>
                {f.options?.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            </div>
          )
          if (f.type === 'newznab') return <NewznabIndexers key={f.name} value={vals[f.name] ?? ''} onChange={v => set(f.name, v)} />
          if (f.type === 'libs') return (
            <MoreLibraries key={f.name} value={vals[f.name] ?? ''} onChange={v => set(f.name, v)} libs={result?.libraries ?? []}
              taken={contentLangs().map(l => vals[libKey(l.code)]).filter(Boolean)} label={f.label} hint={f.hint} />
          )
          if (f.type === 'library') {
            const libs = result?.libraries ?? []
            const known = libs.some(l => l.id === vals[f.name])
            return (
              <div key={f.name}>
                <label htmlFor={id} className="mb-1 block text-sm font-semibold">{f.label}</label>
                <select id={id} className={input} value={vals[f.name] ?? ''} onChange={e => set(f.name, e.target.value)}>
                  <option value="">{t('keine')}</option>
                  {libs.map(l => <option key={l.id} value={l.id}>{l.name}{l.folders.length ? ` (${l.folders.join(', ')})` : ''}</option>)}
                  {vals[f.name] && !known && <option value={vals[f.name]}>{vals[f.name]}</option>}
                </select>
                {!result && <p className="mt-1 text-xs text-muted">{t('Bibliotheken werden geladen …')}</p>}
              </div>
            )
          }
          if (f.type === 'checkbox') return (
            <label key={f.name} className="flex min-h-10 items-center gap-2 text-sm md:col-span-2">
              <input type="checkbox" checked={['1', 'true', 'ja', 'yes', 'on'].includes((vals[f.name] ?? '').toLowerCase())} onChange={e => set(f.name, e.target.checked ? '1' : '0')} className="h-4 w-4" />
              {f.label}
            </label>
          )
          const secret = meta?.kind === 'secret'
          return (
            <div key={f.name}>
              <label htmlFor={id} className="mb-1 flex items-center gap-2 text-sm font-semibold">
                {f.label}
                {meta?.source === 'env' && <span className="rounded bg-surface-2 px-1.5 text-xs font-normal text-muted" title={t('Kommt aus der Datei .env. Speichern hier überschreibt ihn.')}>{t('aus .env')}</span>}
              </label>
              <input id={id} className={input} type={secret ? 'password' : 'text'} autoComplete="off" value={vals[f.name] ?? ''}
                placeholder={secret && meta?.set ? t('gesetzt, leer lassen zum Behalten') : ''} onChange={e => set(f.name, e.target.value)} />
              {paths[f.name] ? <p className={`mt-1 text-xs ${paths[f.name].ok ? 'text-muted' : 'text-bad'}`}>{paths[f.name].text}</p>
                : f.hint && <p className="mt-1 text-xs text-muted">{f.hint}</p>}
            </div>
          )
        })}
      </div>
      {result?.indexers && result.indexers.length > 0 && (
        <div className="mt-4 overflow-x-auto text-sm">
          <table className="w-full text-left">
            <thead className="text-xs text-faint"><tr><th className="py-1 pr-3">{t('Indexer')}</th><th className="py-1 pr-3">{t('Art')}</th><th className="py-1 pr-3">{t('Hörbücher')}</th><th className="py-1">{t('E-Books (Torrent)')}</th></tr></thead>
            <tbody>
              {result.indexers.map(ix => {
                const key = ix.protocol === 'torrent' ? 'TORRENT_INDEXER_IDS' : 'USENET_INDEXER_IDS'
                return (
                  <tr key={ix.id} className="border-t border-line">
                    <td className="py-1.5 pr-3">{ix.name}{!ix.enabled && <span className="text-xs text-muted"> {t('(aus)')}</span>}</td>
                    <td className="py-1.5 pr-3 text-muted">{ix.protocol === 'torrent' ? t('Torrent') : t('Usenet')}</td>
                    <td className="py-1.5 pr-3"><input type="checkbox" aria-label={t('{{v0}} für Hörbücher', { v0: ix.name })} checked={ids(key).has(String(ix.id))} onChange={() => toggle(key, ix.id)} className="h-4 w-4" /></td>
                    <td className="py-1.5">{ix.protocol === 'torrent' && <input type="checkbox" aria-label={t('{{v0}} für E-Books', { v0: ix.name })} checked={ids('EBOOK_TORRENT_INDEXER_IDS').has(String(ix.id))} onChange={() => toggle('EBOOK_TORRENT_INDEXER_IDS', ix.id)} className="h-4 w-4" />}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {group.test && <Button onClick={test} disabled={busy !== null}>{busy === 'test' ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <PlugZap size={15} aria-hidden />}{t('Verbindung testen')}</Button>}
        <Button variant="primary" onClick={save} disabled={busy !== null}><Save size={15} aria-hidden />{saveLabel}</Button>
        {result && <span role="status" className={`inline-flex items-center gap-1.5 text-sm ${result.ok ? '' : 'text-bad'}`}>{result.ok ? <CheckCircle2 size={15} style={{ color: 'var(--ok)' }} aria-hidden /> : <CircleAlert size={15} aria-hidden />}{result.text}</span>}
        {msg && <span role="status" className={`text-sm ${msg.ok ? 'text-muted' : 'text-bad'}`}>{msg.text}</span>}
      </div>
    </div>
  )
}
