import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, FolderInput, Loader2, Undo2 } from 'lucide-react'
import { api, fmtDateTime, fmtNum, useData } from './api'
import { Button, Chip } from './ui'
import { t } from './i18n'

interface Proposal {
  book_id: number; title: string; author: string | null; lang: string; series: string | null; series_id: number | null
  from: string; to: string; problems: string[]; kind: 'name' | 'group'
}
interface Moved { id: number; book_id: number; title: string | null; lang: string | null; old_rel: string; new_rel: string; moved_at: string; abs_ok: number }
interface Job { running: boolean; done: number; total: number; current: string | null; failed: { book_id: number; title: string | null; error: string }[]; text: string | null }
interface Overview {
  scheme_series: string; scheme_single: string; total: number; fits: number; ready_count: number; blocked_count: number
  kinds: { name: number; group: number }; ready: Proposal[]; blocked: Proposal[]; moved: Moved[]; job: Job
}

type Show = 'name' | 'group' | 'blocked' | 'moved'
const BATCH = 25

function Path({ from, to }: { from: string; to: string }) {
  return (
    <p className="break-words text-muted">
      <span>{from}</span>
      <ArrowRight size={13} className="mx-1 inline align-[-2px]" aria-label={t('wird zu')} />
      <span className="text-text">{to || '–'}</span>
    </p>
  )
}

/** Ordnerstruktur prüfen: Bücher, die nicht nach dem eingestellten Schema liegen, mit Vorschlag alt → neu. */
export function FolderCheckPanel() {
  const { data, reload } = useData<Overview>('/folders/check')
  const [show, setShow] = useState<Show>('name')
  const [busy, setBusy] = useState<number | 'all' | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [job, setJob] = useState<Job | null>(null)
  const following = useRef(false)
  /** Der Sammelumzug läuft im Hintergrund: Stand alle zwei Sekunden abfragen, am Ende die Liste neu laden. */
  const follow = useCallback(async () => {
    if (following.current) return
    following.current = true
    try {
      for (;;) {
        await new Promise(r => setTimeout(r, 2000))
        const j = await api<Job>('/folders/check/job')
        setJob(j)
        if (!j.running) { setMsg(j.text); break }
      }
    } catch (e) { setMsg((e as Error).message) } finally {
      following.current = false; setJob(null); reload()
    }
  }, [reload])
  useEffect(() => {  // Seite während eines Laufs geöffnet
    if (!data?.job.running) return
    const tx = setTimeout(follow, 0)
    return () => clearTimeout(tx)
  }, [data, follow])
  if (!data) return <div className="skeleton h-32 rounded-xl" />
  const now = job ?? data.job
  const running = now.running
  const run = async (key: number | 'all', path: string, body?: object) => {
    setBusy(key); setMsg(null)
    try {
      const r = await api<{ text: string }>(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
      setMsg(r.text)
      if (key === 'all') follow()
      else reload()
    } catch (e) { setMsg((e as Error).message) } finally { setBusy(null) }
  }
  const items = show === 'blocked' ? data.blocked : data.ready.filter(p => p.kind === show)
  const moveAll = () => {
    const ids = items.slice(0, BATCH).map(p => p.book_id)
    if (ids.length && confirm(t('{{v0}} Buchordner jetzt verschieben?', { v0: ids.length }))) run('all', '/folders/check/move', { book_ids: ids })
  }
  return (
    <div className="rounded-xl border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Chip active={show === 'name'} onClick={() => setShow('name')} count={data.kinds.name}>{t('Buchordner')}</Chip>
        <Chip active={show === 'group'} onClick={() => setShow('group')} count={data.kinds.group}>{t('Serie oder Autor')}</Chip>
        <Chip active={show === 'blocked'} onClick={() => setShow('blocked')} count={data.blocked_count}>{t('Mit Hindernis')}</Chip>
        <Chip active={show === 'moved'} onClick={() => setShow('moved')} count={data.moved.length}>{t('Verschoben')}</Chip>
        <span className="ml-auto text-sm text-muted">{t('Nach Schema: {{v0}} von {{v1}} Büchern', { v0: fmtNum(data.fits), v1: fmtNum(data.total) })}</span>
      </div>
      <p className="mt-2 text-sm text-muted">
        {show === 'name' && t('Nur der Ordner des Buchs heisst anders als nach dem Schema.')}
        {show === 'group' && t('Das Buch käme in einen anderen Ordner für Serie oder Autor. Das folgt den Angaben in ABW; bitte zuerst prüfen, ob die Serie stimmt.')}
        {show === 'blocked' && t('Diese Bücher lassen sich nicht mit einem Klick verschieben.')}
        {show === 'moved' && t('Von ABW verschobene Buchordner. «Zurück» stellt den alten Ort wieder her.')}
        {show !== 'moved' && ' ' + t('Verschieben benennt den Ordner im selben Laufwerk um: Audiobookshelf behält das Buch mit Hörfortschritt, Lesezeichen und Sammlungen, Hardlinks bleiben bestehen. Schema unter Einstellungen › Ordner.')}
      </p>
      {running
        ? (
          <p role="status" className="mt-2 flex items-center gap-2 text-sm">
            <Loader2 size={14} className="animate-spin" aria-hidden />
            {t('{{v0}} von {{v1}} verschoben', { v0: now.done + now.failed.length, v1: now.total })}
            {now.current && <span className="truncate text-muted">· {now.current}</span>}
          </p>
        )
        : msg && <p role="status" className="mt-2 text-sm">{msg}</p>}
      {show !== 'moved' && show !== 'blocked' && items.length > 0 && (
        <div className="mt-3">
          <Button disabled={busy !== null || running} onClick={moveAll}>
            {busy === 'all' || running ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <FolderInput size={14} aria-hidden />}
            {t('Die ersten {{v0}} verschieben', { v0: Math.min(BATCH, items.length) })}
          </Button>
        </div>
      )}
      {show === 'moved' ? (
        data.moved.length === 0
          ? <p className="mt-3 text-sm text-muted">{t('Keine Bücher in dieser Liste.')}</p>
          : (
            <ul className="mt-3 divide-y divide-line text-sm">
              {data.moved.map(m => (
                <li key={m.id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:gap-3">
                  <div className="min-w-0 sm:flex-1">
                    <span className="font-medium">{m.title ?? m.new_rel}</span>
                    <span className="text-muted"> · {fmtDateTime(m.moved_at)}{!m.abs_ok && ' · ' + t('Audiobookshelf hatte den Ort noch nicht gemeldet')}</span>
                    <Path from={m.old_rel} to={m.new_rel} />
                  </div>
                  <Button variant="ghost" disabled={busy !== null || running} onClick={() => run(m.id, `/folders/check/undo/${m.id}`)}>
                    {busy === m.id ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <Undo2 size={14} aria-hidden />}{t('Zurück')}
                  </Button>
                </li>
              ))}
            </ul>
          )
      ) : items.length === 0
        ? <p className="mt-3 text-sm text-muted">{t('Keine Bücher in dieser Liste.')}</p>
        : (
          <ul className="mt-3 divide-y divide-line text-sm">
            {items.map(p => (
              <li key={p.book_id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:gap-3">
                <div className="min-w-0 sm:flex-1">
                  {p.series_id ? <Link to={`/serie/${p.series_id}`} className="font-medium hover:underline">{p.title}</Link> : <span className="font-medium">{p.title}</span>}
                  {p.author && <span className="text-muted"> · {p.author}</span>}
                  <span className="text-muted"> · {p.lang.toUpperCase()}</span>
                  <Path from={p.from} to={p.to} />
                  {p.problems.length > 0 && <p className="text-bad">{p.problems.join(' · ')}</p>}
                </div>
                {p.problems.length === 0 && (
                  <Button variant="ghost" disabled={busy !== null || running} onClick={() => run(p.book_id, '/folders/check/move', { book_ids: [p.book_id] })}>
                    {busy === p.book_id ? <Loader2 size={14} className="animate-spin" aria-hidden /> : <FolderInput size={14} aria-hidden />}{t('Verschieben')}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
    </div>
  )
}
