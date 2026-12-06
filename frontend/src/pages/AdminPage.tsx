import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, ClipboardCheck, HardDrive, Loader2, Pause, Play, Wrench } from 'lucide-react'
import { api, fmtDateTime, useData } from '../api'
import { Button, ErrorBox, Page, Section } from '../ui'
import { CleanupPanel } from '../Cleanup'
import { ConvertPanel } from '../Convert'
import { UpgradePanel } from '../Upgrade'
import { AsinPanel } from '../Asin'
import { FolderCheckPanel } from '../FolderCheck'
import { FeatureHint } from '../Features'
import { locale, t } from '../i18n'

interface Run { id: number; key: string; name: string; started: string; finished: string | null; status: string; message: string | null }
interface Task { key: string; name: string; description: string; interval_min: number; running: boolean; queued: boolean; progress: string; last: Run | null; next: string | null }
interface Tasks { tasks: Task[]; runs: Run[] }
interface Damaged { book_id: number; title: string; series: string | null; series_id: number | null; detail: string; download_state: string | null }
interface Auto {
  paused: boolean; min_free_gb: number; space: { name: string; free_gb: number; total_gb: number }[]
  auto_search: boolean; auto_import: boolean; auto_cleanup: boolean; auto_convert: boolean; auto_chapters: boolean; auto_embed: boolean
  auto_integrity: boolean; auto_upgrade: boolean; auto_asin: boolean; asin: { checked: number; total: number; set: number; report: number }; auto_ebook: boolean; auto_ebook_upcoming: boolean; auto_ebook_listening: boolean
  notify_ebook: boolean; auto_author_series: boolean; notify: boolean; notify_configured: boolean; import_enabled: boolean
  embed: { ok: number; failed: number; busy: number; open: number }; integrity: { total: number; checked: number; damaged: Damaged[] }
  batch: number; open: number; due: number; never: number; unsure: unknown[]
}
type SwitchKey = 'auto_search' | 'auto_import' | 'auto_cleanup' | 'auto_convert' | 'auto_chapters' | 'auto_embed' | 'auto_integrity' | 'auto_upgrade' | 'auto_asin'
  | 'auto_ebook' | 'auto_ebook_upcoming' | 'auto_ebook_listening' | 'notify_ebook' | 'auto_author_series' | 'notify'
interface TileDef { task: string; title: string; hint: string; sw?: SwitchKey; subs?: { key: SwitchKey; label: string; needsImport?: boolean }[]; info?: (a: Auto) => string; test?: string }
interface Group { n: number; title: string; hint: string; tiles: TileDef[] }

/** Die Kacheln, geordnet nach dem Weg eines Buchs. Was hier fehlt, läuft als Hintergrund-Abgleich immer. */
const GROUPS: Group[] = [
  { n: 1, title: t('Suchen'), hint: t('fehlende Bände finden und laden'), tiles: [
    { task: 'auto', title: t('Automatische Suche'), sw: 'auto_search', hint: t('Sucht fällige fehlende Bände überwachter Serien und lädt sichere Treffer sofort. Nach erfolgloser Suche wartet ein Band 1, 2, 4, dann 7 Tage.'),
      info: a => t('{{v0}} fällig · {{v1}} im Suchbereich · {{v2}} nie gesucht', { v0: a.due.toLocaleString(locale()), v1: a.open.toLocaleString(locale()), v2: a.never.toLocaleString(locale()) }) },
    { task: 'upgrade', title: t('Qualitäts-Upgrade'), sw: 'auto_upgrade', hint: t('Sucht stündlich für bis zu drei Bücher mit schwacher Tonqualität eine bessere Fassung und ersetzt nur, wenn die Prüfung sie eindeutig besser findet. Liste unter «Werkzeuge».') },
  ] },
  { n: 2, title: t('Ankommen & Ablegen'), hint: t('was nach dem Download passiert'), tiles: [
    { task: 'verify', title: t('Ankunftsprüfung'), hint: t('Prüft angekommene Hörbücher: Dateien, Laufzeit gegen Audible, Tags und gesprochene Ansage.'),
      subs: [{ key: 'auto_import', label: t('Bestandene Bücher selbst ablegen'), needsImport: true }] },
    { task: 'cleanup', title: t('Aufräumen'), sw: 'auto_cleanup', hint: t('Verschiebt Download-Reste einen Tag nach Abschluss in den Papierkorb. Endgültig gelöscht wird nur von Hand.') },
  ] },
  { n: 3, title: t('Bestand pflegen'), hint: t('Dateien im Bestand verbessern'), tiles: [
    { task: 'convert', title: t('MP3 zu M4B umwandeln'), sw: 'auto_convert', hint: t('Wandelt jede Stunde ein Buch aus vielen Dateien in eine M4B mit Kapiteln um, kleinste zuerst. Die Originale gehen in den Papierkorb.') },
    { task: 'chapters', title: t('Kapitel ergänzen'), sw: 'auto_chapters', hint: t('Setzt bei Büchern aus einer Datei ohne Kapitel die Kapitel von Audible in Audiobookshelf, wenn die Laufzeit passt. Die Datei bleibt unverändert.') },
    { task: 'asin', title: t('ASIN im Bestand abgleichen'), sw: 'auto_asin', hint: t('Ordnet Bücher ihrer Audible-Ausgabe zu, über Titel, Sprecher, Laufzeit und Kapitelmarken. Fehlende ASINs setzt die Aufgabe nur bei sicherem Treffer; passt eine vorhandene ASIN schlechter als eine andere Ausgabe, steht das unter «Werkzeuge».'),
      info: a => t('Geprüft: {{v0}} von {{v1}} Büchern', { v0: a.asin.checked.toLocaleString(locale()), v1: a.asin.total.toLocaleString(locale()) }) + (a.asin.set ? ' · ' + t('{{v0}} gesetzt', { v0: a.asin.set }) : '') + (a.asin.report ? ' · ' + t('{{v0}} zu prüfen', { v0: a.asin.report }) : '') },
    { task: 'embed', title: t('Metadaten in die Dateien schreiben'), sw: 'auto_embed', hint: t('Lässt Audiobookshelf Titel, Sprecher, Serie, Cover und Kapitel in die Dateien der von ABW abgelegten Bücher schreiben und prüft danach die Tags. Verändert die Dateien.'),
      info: a => t('Eingebettet: {{v0}}, offen: {{v1}}, fehlgeschlagen: {{v2}}', { v0: a.embed.ok, v1: a.embed.open + a.embed.busy, v2: a.embed.failed }) },
    { task: 'integrity', title: t('Bestand auf Schäden prüfen'), sw: 'auto_integrity', hint: t('Liest nachts (01–07 Uhr) jede Datei einmal ganz und sucht Lücken aus Null-Bytes. Beschädigte Bücher werden neu gesucht und nach bestandener Prüfung ersetzt.'),
      info: a => t('Geprüft: {{v0}} von {{v1}} Büchern', { v0: a.integrity.checked.toLocaleString(locale()), v1: a.integrity.total.toLocaleString(locale()) }) + (a.integrity.damaged.length ? ' · ' + t('{{v0}} beschädigt', { v0: a.integrity.damaged.length }) : '') },
  ] },
  { n: 4, title: t('E-Books'), hint: t('EPUB neben das Hörbuch legen'), tiles: [
    { task: 'ebook_auto', title: t('E-Books suchen'), hint: t('Sucht EPUBs über Usenet, sonst EBookBay und Internet Archive, je drei Bücher pro Lauf. Jedes EPUB wird nach dem Download geprüft und kommt in den Buchordner.'),
      subs: [
        { key: 'auto_ebook', label: t('Zu neu abgelegten Hörbüchern') },
        { key: 'auto_ebook_listening', label: t('Zu Serien, die gerade gehört werden') },
        { key: 'auto_ebook_upcoming', label: t('Vorab zu angekündigten Bänden'), needsImport: true },
        { key: 'notify_ebook', label: t('Melden, wenn ein E-Book abgelegt ist') },
      ] },
  ] },
  { n: 5, title: t('Bibliothek erweitern'), hint: t('neue Serien und Wünsche aufnehmen'), tiles: [
    { task: 'author_series', title: t('Serien gehörter Autoren aufnehmen'), sw: 'auto_author_series', hint: t('Hat irgendein Benutzer ein Buch fertig gehört, kommen alle Serien dieses Autors in allen Sprachen mit Bibliothek in die Bibliothek und werden gesucht. Ohne gekürzte Fassungen; entfernte Serien bleiben weg.') },
    { task: 'wishlist', title: t('Wunschliste abgleichen'), hint: t('Liest die verknüpften Goodreads-Regale, sucht die Bücher bei Audible und nimmt Treffer als fehlend auf; die Suche läuft dann mit Vorrang.') },
  ] },
  { n: 6, title: t('Meldungen'), hint: t('Glocke, Push, ntfy und Webhook'), tiles: [
    { task: 'notify', title: t('Meldungen über ntfy und Webhook'), sw: 'notify', test: '/notify/test', hint: t('Meldet neue Bücher im Bestand, angekündigte Bände und Fälle für «Prüfen» an ntfy oder einen Webhook. Glocke und Push laufen immer; sie stellt jeder Benutzer selbst ein.') },
  ] },
]
const TILE_TASKS = new Set(GROUPS.flatMap(g => g.tiles.map(x => x.task)))
const PAUSABLE = new Set<SwitchKey>(['auto_search', 'auto_import', 'auto_cleanup', 'auto_convert', 'auto_chapters', 'auto_embed', 'auto_integrity', 'auto_upgrade', 'auto_asin', 'auto_ebook', 'auto_ebook_upcoming', 'auto_ebook_listening', 'auto_author_series'])

const every = (min: number) => min === 1 ? t('jede Minute') : min < 60 ? t('alle {{v0}} Minuten', { v0: min }) : min === 60 ? t('stündlich') : min < 1440 ? t('alle {{v0}} Stunden', { v0: min / 60 }) : t('täglich')

/** Ist die Kachel eingeschaltet? Ohne Hauptschalter: an, sobald ein Häkchen gesetzt ist (E-Books) oder immer. */
function tileOn(d: TileDef, a: Auto): boolean {
  if (d.sw) return a[d.sw]
  const own = (d.subs ?? []).filter(s => s.key !== 'notify_ebook' && s.key !== 'auto_import')
  return own.length ? own.some(s => a[s.key]) : true
}
const tileFailed = (task: Task | undefined) => !!task?.last && task.last.status === 'error' && !task.running

function Toggle({ on, label, onChange, disabled, paused }: { on: boolean; label: string; onChange: (v: boolean) => void; disabled?: boolean; paused?: boolean }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} disabled={disabled} onClick={() => onChange(!on)}
      className={`relative h-7 w-12 shrink-0 rounded-full transition-colors duration-150 disabled:opacity-50 ${on ? (paused ? 'bg-[color:var(--warn)]/60' : 'bg-accent-strong') : 'bg-surface-2 ring-1 ring-line'}`}>
      <span className={`absolute left-0.5 top-0.5 h-6 w-6 rounded-full bg-white shadow transition-transform duration-150 ${on ? 'translate-x-5' : ''}`} />
    </button>
  )
}

function RunLine({ task }: { task?: Task }) {
  if (!task) return null
  const color = task.running ? 'var(--load)' : !task.last ? 'var(--faint)' : task.last.status === 'ok' ? 'var(--ok)' : 'var(--bad)'
  const text = task.running ? t('Läuft') : task.queued ? t('Eingereiht') : !task.last ? t('Noch nie gelaufen')
    : `${task.last.status === 'ok' ? t('Erfolgreich') : t('Fehler')}, ${fmtDateTime(task.last.started)}`
  return (
    <div className="min-w-0 text-xs text-muted">
      <p className="truncate"><span style={{ color }} aria-hidden>● </span>{text}</p>
      <p className="truncate text-faint">{every(task.interval_min)}{task.next && !task.running ? ` · ${t('nächster')} ${fmtDateTime(task.next)}` : ''}</p>
    </div>
  )
}

function useAdminData() {
  const tasks = useData<Tasks>('/tasks', 4000)
  const auto = useData<Auto>('/automation', 10000)
  const [err, setErr] = useState<string | null>(null)
  const set = async (body: Partial<Record<SwitchKey | 'paused', boolean>> | { min_free_gb: number }) => {
    setErr(null)
    try { await api('/automation', { method: 'POST', body: JSON.stringify(body) }); auto.reload() } catch (e) { setErr((e as Error).message) }
  }
  const run = async (key: string) => {
    setErr(null)
    try { await api(`/tasks/${key}/run`, { method: 'POST' }); tasks.reload() } catch (e) { setErr((e as Error).message) }
  }
  return { tasks, auto, err, set, run }
}

function PauseButton({ paused, onChange }: { paused: boolean; onChange: (v: boolean) => void }) {
  return (
    <Button variant={paused ? 'primary' : 'ghost'} onClick={() => onChange(!paused)}>
      {paused ? <Play size={15} aria-hidden /> : <Pause size={15} aria-hidden />}{paused ? t('Automatik fortsetzen') : t('Alles pausieren')}
    </Button>
  )
}

function PausedNote() {
  return (
    <p role="status" className="mt-6 flex items-start gap-3 rounded-xl border p-4 text-sm" style={{ borderColor: 'color-mix(in srgb, var(--warn) 45%, transparent)', background: 'color-mix(in srgb, var(--warn) 10%, transparent)' }}>
      <Pause size={18} aria-hidden className="mt-0.5 shrink-0" style={{ color: 'var(--warn)' }} />
      {t('Die Automatik ist pausiert. Die Schalter bleiben gespeichert und gelten wieder, sobald du fortsetzt. Aufgaben mit Schalter laufen bis dahin auch von Hand nicht; Abgleiche, Downloads und Meldungen laufen weiter.')}
    </p>
  )
}

function Tile({ def, task, a, set, run }: { def: TileDef; task?: Task; a: Auto; set: (b: Partial<Record<SwitchKey, boolean>>) => void; run: (k: string) => void }) {
  const [more, setMore] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const on = tileOn(def, a)
  const failed = tileFailed(task)
  const paused = a.paused && on && (!def.sw || PAUSABLE.has(def.sw))
  const always = !def.sw && !def.subs?.some(s => s.key !== 'notify_ebook' && s.key !== 'auto_import')
  const blocked = def.sw === 'notify' && !a.notify_configured
  const state = task?.running ? [t('Läuft gerade'), 'var(--load)'] : paused ? [t('Pausiert'), 'var(--warn)'] : on ? [always ? t('Läuft immer') : t('Läuft selbständig'), 'var(--ok)'] : [t('Aus · nur von Hand'), 'var(--faint)']
  return (
    <article className={`flex flex-col gap-3 rounded-2xl p-4 ${failed ? 'border border-[color:var(--bad)]/50 bg-surface' : on ? 'border border-line bg-surface' : 'border border-dashed border-line bg-bg'}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-base font-semibold">{def.title}</h3>
          <p className="text-xs font-semibold" style={{ color: state[1] }}>{state[0]}</p>
        </div>
        {def.sw && <Toggle on={a[def.sw]} paused={paused} disabled={blocked} label={t('{{v0}} automatisch', { v0: def.title })} onChange={v => set({ [def.sw as SwitchKey]: v })} />}
      </div>
      <p className={`text-sm text-muted ${more ? '' : 'line-clamp-3'}`}>
        {blocked ? t('Weder ntfy noch ein Webhook ist eingerichtet (unter Verbindungen, Meldungen).') : def.hint}
      </p>
      {def.hint.length > 150 && !blocked && <button type="button" onClick={() => setMore(!more)} className="-mt-2 self-start text-xs font-medium text-accent hover:underline">{more ? t('Weniger') : t('Mehr')}</button>}
      {def.info && <p className="text-xs text-muted">{def.info(a)}</p>}
      {def.test && !blocked && <button type="button" onClick={async () => { setNote(null); try { await api(def.test as string, { method: 'POST' }); setNote(t('Testmeldung gesendet.')) } catch (e) { setNote((e as Error).message) } }}
        className="-mt-1 self-start text-sm font-medium text-accent hover:underline">{t('Testmeldung senden')}</button>}
      {note && <p role="status" className="text-sm">{note}</p>}
      {def.subs && (
        <div className="flex flex-col rounded-xl bg-bg px-3 py-1">
          {def.subs.map(s => {
            const off = (s.needsImport && !a.import_enabled) || false
            return (
              <label key={s.key} className={`flex min-h-10 items-center gap-3 text-sm ${off ? 'opacity-50' : 'cursor-pointer'}`}>
                <input type="checkbox" checked={a[s.key]} disabled={off} onChange={e => set({ [s.key]: e.target.checked })} className="h-[18px] w-[18px] accent-[color:var(--accent-strong)]" />
                <span>{s.label}{off && <span className="text-faint"> · {t('Ablage ist ausgeschaltet (ABW_IMPORT_ENABLED)')}</span>}</span>
              </label>
            )
          })}
        </div>
      )}
      {task?.running && task.progress && <p className="rounded-lg bg-surface-2 px-3 py-2 text-sm" aria-live="polite">{task.progress}</p>}
      {!task?.running && failed && task?.last?.message && <p className="rounded-lg bg-surface-2 px-3 py-2 text-sm" style={{ color: 'var(--bad)' }}>{task.last.message}</p>}
      <div className="mt-auto flex items-center justify-between gap-3 border-t border-line pt-3">
        <RunLine task={task} />
        <Button onClick={() => run(def.task)} disabled={!task || task.running || task.queued}>
          {task?.running ? <Loader2 size={14} aria-hidden className="animate-spin" /> : <Play size={14} aria-hidden />}{task?.running ? t('Läuft') : task?.queued ? t('Eingereiht') : t('Jetzt starten')}
        </Button>
      </div>
    </article>
  )
}

type Filter = 'all' | 'on' | 'off' | 'err'

/** Verwaltung › Automatik: jede Aufgabe als Kachel mit Schalter, Häkchen und «Jetzt starten». */
export function AutomationPage() {
  const { tasks, auto, err, set, run } = useAdminData()
  const [filter, setFilter] = useState<Filter>('all')
  const error = tasks.error && !tasks.data ? tasks.error : auto.error && !auto.data ? auto.error : null
  if (error) return <Page title={t('Automatik')}><ErrorBox message={error} onRetry={() => { tasks.reload(); auto.reload() }} /></Page>
  if (!tasks.data || !auto.data) return <Page title={t('Automatik')}><div className="skeleton h-64 rounded-2xl" /></Page>
  const a = auto.data
  const byKey = new Map(tasks.data.tasks.map(x => [x.key, x]))
  const all = GROUPS.flatMap(g => g.tiles)
  const count = { all: all.length, on: all.filter(d => tileOn(d, a)).length, off: all.filter(d => !tileOn(d, a)).length, err: all.filter(d => tileFailed(byKey.get(d.task))).length }
  const show = (d: TileDef) => filter === 'all' || (filter === 'on' && tileOn(d, a)) || (filter === 'off' && !tileOn(d, a)) || (filter === 'err' && tileFailed(byKey.get(d.task)))
  const background = tasks.data.tasks.filter(x => !TILE_TASKS.has(x.key))
  const chip = (k: Filter, label: string) => (
    <button key={k} type="button" aria-pressed={filter === k} onClick={() => setFilter(k)}
      className={`min-h-9 rounded-full px-3.5 text-sm font-semibold ${filter === k ? 'bg-accent-strong text-on-accent' : 'border border-line bg-surface text-muted hover:text-text'}`}>
      {label} <span className="opacity-70">{count[k]}</span>
    </button>
  )
  return (
    <Page title={t('Automatik')} subtitle={t('Jede Kachel ist eine Aufgabe. Der Schalter lässt sie selbständig laufen, «Jetzt starten» stösst sie sofort an.')}
      actions={<PauseButton paused={a.paused} onChange={v => set({ paused: v })} />}>
      {a.paused && <PausedNote />}
      {err && <p role="status" className="mt-4 text-sm">{err}</p>}
      <div role="group" aria-label={t('Filter')} className="mt-6 flex flex-wrap gap-2">
        {chip('all', t('Alle'))}{chip('on', t('An'))}{chip('off', t('Aus'))}{chip('err', t('Mit Fehler'))}
      </div>
      {GROUPS.map(g => {
        const tiles = g.tiles.filter(show)
        if (!tiles.length) return null
        return (
          <section key={g.n} className="mt-8">
            <div className="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span className="flex h-7 w-7 items-center justify-center self-center rounded-full bg-accent/15 text-sm font-bold text-accent">{g.n}</span>
              <h2 className="font-[family-name:var(--font-display)] text-xl font-bold">{g.title}</h2>
              <span className="text-sm text-faint">{g.hint}</span>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-3">
              {tiles.map(d => <Tile key={d.task} def={d} task={byKey.get(d.task)} a={a} set={set} run={run} />)}
            </div>
            {g.n === 1 && (
              <label className="mt-3 flex flex-wrap items-center gap-2 text-sm">
                <HardDrive size={16} aria-hidden className="text-muted" /><span className="font-semibold">{t('Mindest-Speicherplatz')}</span>
                <select className="min-h-9 rounded-lg border border-line bg-surface-2 px-2" value={a.min_free_gb} onChange={e => set({ min_free_gb: Number(e.target.value) })}>
                  {[0, 5, 10, 20, 50, 100].map(v => <option key={v} value={v}>{v === 0 ? t('aus') : t('{{v0}} GB', { v0: v })}</option>)}
                </select>
                <span className="text-muted">{t('Darunter startet kein neuer Download.')} {a.space.map(s => t('{{v0}}: {{v1}} GB frei', { v0: s.name, v1: s.free_gb.toLocaleString(locale()) })).join(' · ')}</span>
              </label>
            )}
          </section>
        )
      })}
      {filter === 'all' && (
        <Section title={t('Hintergrund-Abgleiche')} hint={t('laufen immer, nur lesend oder ohne Risiko')}>
          <ul className="grid grid-cols-1 gap-x-6 rounded-2xl border border-line bg-surface px-4 md:grid-cols-2">
            {background.map(x => (
              <li key={x.key} className="flex min-h-14 items-center gap-3 border-b border-line py-2 last:border-b-0 md:[&:nth-last-child(2)]:border-b-0">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold" title={x.description}>{x.name}</p>
                  <RunLine task={x} />
                </div>
                <button type="button" onClick={() => run(x.key)} disabled={x.running || x.queued} aria-label={t('{{v0}} jetzt starten', { v0: x.name })}
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-line text-accent hover:bg-surface-2 disabled:opacity-50">
                  {x.running ? <Loader2 size={14} aria-hidden className="animate-spin" /> : <Play size={14} aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </Page>
  )
}

interface Overview {
  metrics: { downloads_active: number; review_open: number; missing_monitored: number; books_owned: number; next_release: { title: string; release_date: string; series: string | null } | null }
  paused: boolean; done_week: number
  failed_tasks: { key: string; name: string; started: string; message: string | null }[]
  recent: { id: number; state: string; source: string; updated: string; error: string | null; title: string; sequence: string | null; series: string | null; series_id: number | null }[]
}

const STATE: Record<string, [string, string]> = {
  done: [t('Abgelegt'), 'var(--ok)'], failed: [t('Fehlgeschlagen'), 'var(--bad)'], review: [t('Wartet auf Prüfen'), 'var(--review)'],
  queued: [t('Lädt'), 'var(--load)'], downloading: [t('Lädt'), 'var(--load)'], arrived: [t('In Prüfung'), 'var(--info)'], verified: [t('In Prüfung'), 'var(--info)'],
}

function Attention({ to, tone, icon, title, text }: { to: string; tone: 'warn' | 'bad'; icon: ReactNode; title: string; text: string }) {
  return (
    <Link to={to} className="flex gap-3 rounded-2xl border p-4 hover:bg-surface-2" style={{ borderColor: `color-mix(in srgb, var(--${tone}) 40%, transparent)`, background: `color-mix(in srgb, var(--${tone}) 8%, transparent)` }}>
      <span className="mt-0.5 shrink-0" style={{ color: `var(--${tone})` }}>{icon}</span>
      <span className="min-w-0"><span className="block font-semibold">{title}</span><span className="block text-sm text-muted">{text}</span></span>
    </Link>
  )
}

function Kpi({ label, value, sub, bar }: { label: string; value: string; sub: string; bar?: number }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4">
      <p className="text-sm text-muted">{label}</p>
      <p className="tabular mt-1 font-[family-name:var(--font-display)] text-3xl font-bold">{value}</p>
      {bar !== undefined && <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface-2"><div className="h-full" style={{ width: `${Math.min(100, bar)}%`, background: bar > 90 ? 'var(--bad)' : bar > 80 ? 'var(--warn)' : 'var(--ok)' }} /></div>}
      <p className="mt-1 text-sm text-muted">{sub}</p>
    </div>
  )
}

/** Verwaltung › Übersicht: was ABW gerade tut und was dich braucht. */
export function AdminOverviewPage() {
  const ov = useData<Overview>('/admin/overview', 15000)
  const { tasks, auto, set } = useAdminData()
  const sources = useData<{ sources: { name: string; ok: boolean; hint: string }[] }>('/settings')
  if (ov.error && !ov.data) return <Page title={t('Übersicht')}><ErrorBox message={ov.error} onRetry={ov.reload} /></Page>
  if (!ov.data || !auto.data || !tasks.data) return <Page title={t('Übersicht')}><div className="skeleton h-64 rounded-2xl" /></Page>
  const o = ov.data, a = auto.data
  const byKey = new Map(tasks.data.tasks.map(x => [x.key, x]))
  const low = a.space.filter(s => a.min_free_gb > 0 && s.free_gb < a.min_free_gb)
  const tight = [...a.space].sort((x, y) => x.free_gb / (x.total_gb || 1) - y.free_gb / (y.total_gb || 1))[0]
  const gb = (v: number) => v >= 1000 ? t('{{v0}} TB', { v0: (v / 1000).toLocaleString(locale(), { maximumFractionDigits: 1 }) }) : t('{{v0}} GB', { v0: Math.round(v).toLocaleString(locale()) })
  const attention = [
    o.metrics.review_open + a.unsure.length > 0 && <Attention key="review" to="/pruefen" tone="warn" icon={<ClipboardCheck size={20} aria-hidden />}
      title={t('{{v0}} Fälle in «Prüfen»', { v0: o.metrics.review_open + a.unsure.length })} text={t('Entscheiden und Treffer wählen')} />,
    ...o.failed_tasks.map(f => <Attention key={f.key} to="/verwaltung/automatik" tone="bad" icon={<AlertTriangle size={20} aria-hidden />}
      title={t('{{v0}}: Fehler', { v0: f.name })} text={`${f.message ?? ''} · ${fmtDateTime(f.started)}`} />),
    a.integrity.damaged.length > 0 && <Attention key="damaged" to="/verwaltung/automatik" tone="warn" icon={<Wrench size={20} aria-hidden />}
      title={t('{{v0}} beschädigte Bücher', { v0: a.integrity.damaged.length })} text={a.integrity.damaged.slice(0, 3).map(d => d.title).join(' · ')} />,
    ...low.map(s => <Attention key={s.name} to="/verwaltung/automatik" tone="bad" icon={<HardDrive size={20} aria-hidden />}
      title={t('Wenig Speicher: {{v0}}', { v0: s.name })} text={t('{{v0}} frei, Grenze {{v1}}. Neue Downloads starten nicht.', { v0: gb(s.free_gb), v1: gb(a.min_free_gb) })} />),
  ].filter(Boolean)
  return (
    <Page title={t('Übersicht')} subtitle={t('Was ABW gerade tut und was dich braucht.')} actions={<PauseButton paused={a.paused} onChange={v => set({ paused: v })} />}>
      {a.paused && <PausedNote />}
      <FeatureHint />
      <Section title={t('Braucht dich')}>
        {attention.length ? <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">{attention}</div>
          : <p className="flex items-center gap-2 rounded-2xl border border-line bg-surface p-4 text-sm"><CheckCircle2 size={18} aria-hidden style={{ color: 'var(--ok)' }} />{t('Alles in Ordnung. Nichts wartet auf dich.')}</p>}
      </Section>
      <div className="mt-8 grid grid-cols-2 gap-3 xl:grid-cols-4">
        <Kpi label={t('Downloads aktiv')} value={o.metrics.downloads_active.toLocaleString(locale())} sub={t('laden oder werden geprüft')} />
        <Kpi label={t('Fällige Bände')} value={a.due.toLocaleString(locale())} sub={t('{{v0}} im Suchbereich', { v0: a.open.toLocaleString(locale()) })} />
        <Kpi label={t('Abgelegt, 7 Tage')} value={o.done_week.toLocaleString(locale())} sub={t('{{v0}} Bücher im Bestand', { v0: o.metrics.books_owned.toLocaleString(locale()) })} />
        {tight ? <Kpi label={t('Freier Speicher')} value={gb(tight.free_gb)} bar={tight.total_gb ? 100 - tight.free_gb / tight.total_gb * 100 : undefined} sub={t('{{v0}} von {{v1}}', { v0: tight.name, v1: gb(tight.total_gb) })} />
          : <Kpi label={t('Freier Speicher')} value="–" sub={t('unbekannt')} />}
      </div>
      <div className="mt-8 grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="overflow-hidden rounded-2xl border border-line bg-surface">
          <header className="flex items-center justify-between border-b border-line px-4 py-3">
            <h2 className="font-[family-name:var(--font-display)] text-lg font-bold">{t('Automatik auf einen Blick')}</h2>
            <Link to="/verwaltung/automatik" className="text-sm text-accent hover:underline">{t('Alle Kacheln')}</Link>
          </header>
          <ol className="py-1">
            {GROUPS.map(g => {
              const on = g.tiles.filter(d => tileOn(d, a)).length
              const bad = g.tiles.filter(d => tileFailed(byKey.get(d.task))).length
              const running = g.tiles.some(d => byKey.get(d.task)?.running)
              const color = bad ? 'var(--bad)' : running ? 'var(--load)' : a.paused ? 'var(--warn)' : on ? 'var(--ok)' : 'var(--faint)'
              return (
                <li key={g.n} className="flex items-center gap-3 px-4 py-2.5">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/15 text-xs font-bold text-accent">{g.n}</span>
                  <span className="min-w-0 flex-1">{g.title}</span>
                  <span className="text-sm text-muted">{bad ? t('{{v0}} mit Fehler', { v0: bad }) : running ? t('läuft') : t('{{v0}} von {{v1}} an', { v0: on, v1: g.tiles.length })}</span>
                  <span className="h-2 w-2 rounded-full" style={{ background: color }} aria-hidden />
                </li>
              )
            })}
          </ol>
        </section>
        <section className="overflow-hidden rounded-2xl border border-line bg-surface">
          <header className="flex items-center justify-between border-b border-line px-4 py-3">
            <h2 className="font-[family-name:var(--font-display)] text-lg font-bold">{t('Dienste')}</h2>
            <Link to="/verwaltung/verbindungen" className="text-sm text-accent hover:underline">{t('Verbindungen')}</Link>
          </header>
          <ul className="py-1 text-sm">
            {(sources.data?.sources ?? []).map(s => (
              <li key={s.name} className="flex items-center gap-3 px-4 py-2">
                <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: s.ok ? 'var(--ok)' : 'var(--faint)' }} aria-hidden />
                <span className="min-w-0 flex-1 truncate">{s.name}</span>
                <span className="text-muted">{s.ok ? t('eingerichtet') : t('nicht eingerichtet')}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
      <Section title={t('Zuletzt')} hint={<Link to="/verwaltung/verlauf" className="text-accent hover:underline">{t('Ganzer Verlauf')}</Link>}>
        <ul className="overflow-hidden rounded-2xl border border-line bg-surface text-sm">
          {o.recent.map(r => {
            const [label, color] = STATE[r.state] ?? [r.state, 'var(--muted)']
            const name = [r.series ?? r.title, r.sequence && t('Band {{v0}}', { v0: r.sequence })].filter(Boolean).join(' · ')
            return (
              <li key={r.id} className="flex flex-wrap items-baseline gap-x-4 gap-y-0.5 border-b border-line px-4 py-2.5 last:border-b-0">
                <span className="tabular w-28 shrink-0 text-faint">{fmtDateTime(r.updated)}</span>
                <span className="w-32 shrink-0 font-semibold" style={{ color }}>{label}</span>
                <span className="min-w-0 flex-1">{r.series_id ? <Link to={`/serie/${r.series_id}`} className="hover:underline">{name}</Link> : name}
                  {r.state === 'failed' && r.error && <span className="text-muted"> · {r.error}</span>}</span>
              </li>
            )
          })}
        </ul>
      </Section>
    </Page>
  )
}

/** Verwaltung › Werkzeuge: ASIN-Abgleich, Ordnerstruktur, Upgrade-Liste, Umwandlung und Kapitel, Aufräumen. */
export function ToolsPage() {
  return (
    <Page title={t('Werkzeuge')} subtitle={t('Listen und Handgriffe zu den Aufgaben der Automatik')}>
      <Section title={t('ASIN-Abgleich')} hint={t('Ausgaben, die besser passen als die eingetragene')}><AsinPanel /></Section>
      <Section title={t('Ordnerstruktur')} hint={t('Bücher, die nicht nach dem eingestellten Schema liegen')}><FolderCheckPanel /></Section>
      <Section title={t('Qualitäts-Upgrade')}><UpgradePanel /></Section>
      <Section title={t('Umwandlung und Kapitel')}><ConvertPanel /></Section>
      <Section title={t('Aufräumen')} hint={t('Download-Reste von Usenet und AudioBookBay')}><CleanupPanel /></Section>
    </Page>
  )
}

function RunStatus({ status }: { status: string }) {
  if (status === 'running') return <span className="inline-flex items-center gap-1.5 font-medium" style={{ color: 'var(--load)' }}><Loader2 size={14} className="animate-spin" aria-hidden />{t('Läuft')}</span>
  if (status === 'ok') return <span className="inline-flex items-center gap-1.5 font-medium" style={{ color: 'var(--ok)' }}><CheckCircle2 size={14} aria-hidden />{t('Erfolgreich')}</span>
  return <span className="inline-flex items-center gap-1.5 font-medium" style={{ color: 'var(--bad)' }}><AlertTriangle size={14} aria-hidden />{t('Fehler')}</span>
}

/** Verwaltung › Verlauf: die letzten Läufe aller Aufgaben. */
export function HistoryPage() {
  const { data, error, reload } = useData<Tasks>('/tasks', 5000)
  const [onlyErr, setOnlyErr] = useState(false)
  if (error && !data) return <Page title={t('Verlauf')}><ErrorBox message={error} onRetry={reload} /></Page>
  if (!data) return <Page title={t('Verlauf')}><div className="skeleton h-64 rounded-2xl" /></Page>
  const runs = onlyErr ? data.runs.filter(r => r.status === 'error') : data.runs
  return (
    <Page title={t('Verlauf')} subtitle={t('Routineläufe ohne Fehler erscheinen nur einmal')}
      actions={<label className="flex min-h-10 items-center gap-2 text-sm"><input type="checkbox" checked={onlyErr} onChange={e => setOnlyErr(e.target.checked)} className="h-[18px] w-[18px]" />{t('Nur Fehler')}</label>}>
      <div className="mt-6 overflow-x-auto rounded-2xl border border-line bg-surface">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-faint">
            <tr><th className="px-4 py-3 font-semibold">{t('Aufgabe')}</th><th className="px-4 py-3 font-semibold">{t('Start')}</th><th className="px-4 py-3 font-semibold">{t('Status')}</th><th className="px-4 py-3 font-semibold">{t('Ergebnis')}</th></tr>
          </thead>
          <tbody>
            {runs.map(r => (
              <tr key={r.id} className="border-t border-line">
                <td className="px-4 py-2.5 font-medium">{r.name}</td>
                <td className="tabular px-4 py-2.5 text-muted">{fmtDateTime(r.started)}</td>
                <td className="px-4 py-2.5"><RunStatus status={r.status} /></td>
                <td className="px-4 py-2.5 text-muted">{r.message ?? '–'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Page>
  )
}
