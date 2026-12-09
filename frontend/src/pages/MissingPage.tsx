import { useState } from 'react'
import { Link } from 'react-router-dom'
import { EyeOff, Loader2, Search, WandSparkles } from 'lucide-react'
import { api, fmtDate, langName, langWord, useData, type Book } from '../api'
import { Chip, Cover, Empty, ErrorBox, LangTag, Page } from '../ui'
import { SearchDialog } from '../SearchDialog'
import { useAdmin, useLangs } from '../session'
import { t } from '../i18n'

interface Entry {
  id: number; series_id: number; series: string; lang: string; monitored: boolean; state: 'missing' | 'searching' | 'failed'; group: Group; owned_langs: string[]; title: string; sequence: string | null
  release_date: string | null; runtime_min: number | null; narrator: string | null; cover: string | null; author: string; asin: string | null
}

type Group = 'monitored' | 'other_lang' | 'off'
const STEP = 100
const btn = 'inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-lg border border-line px-3 text-xs font-semibold hover:border-accent hover:text-accent disabled:opacity-60'
// Kleinbuchstaben ohne Akzente, damit «Gotrek» auch «Gótrek» findet
const fold = (tx: string) => tx.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

/** Benutzer ohne Administratorrolle lassen den Band automatisch suchen (lädt nur sichere Treffer). */
function AutoSearch({ e }: { e: Entry }) {
  const [run, setRun] = useState(false)
  const st = useData<{ running: boolean; text: string }>(run ? `/books/${e.id}/autosearch` : null, 2000).data
  const busy = run && (!st || st.running)
  const start = async () => { await api(`/books/${e.id}/autosearch`, { method: 'POST' }); setRun(true) }
  return (
    <>
      <button type="button" onClick={start} disabled={busy} className={btn}>
        {busy ? <Loader2 size={13} aria-hidden className="animate-spin" /> : <WandSparkles size={13} aria-hidden />}{busy ? t('Sucht…') : t('Automatisch suchen')}
      </button>
      {run && st && !st.running && <p role="status" className="basis-full text-xs text-muted">{st.text}</p>}
    </>
  )
}

/** Alle fehlenden, schon erschienenen Bände als Liste, neueste zuerst. */
export default function MissingPage() {
  const admin = useAdmin()
  const langs = useLangs()
  const { data, error, loading, reload } = useData<Entry[]>('/missing')
  const [group, setGroup] = useState<Group | 'all'>('monitored')
  const [lang, setLang] = useState<string>('all')
  const [q, setQ] = useState('')
  const [shown, setShown] = useState(STEP)
  const [pick, setPick] = useState<Entry | null>(null)
  const needle = fold(q.trim())
  const ignore = async (e: Entry) => { await api(`/books/${e.id}/ignore`, { method: 'POST', body: JSON.stringify({ ignored: true }) }); reload() }
  const base = (data ?? []).filter(e => (lang === 'all' || e.lang === lang) && (!needle || fold(`${e.title} ${e.series} ${e.author}`).includes(needle)))
  const count = (g: Group | 'all') => data ? base.filter(e => g === 'all' || e.group === g).length : undefined
  const list = base.filter(e => group === 'all' || e.group === group)
  return (
    <Page title={t('Fehlend')} subtitle={data ? t('{{v0}} fehlende Bände', { v0: list.length }) : t('Wird geladen')}>
      <div className="mb-5 flex flex-wrap items-center gap-2">
        <Chip active={group === 'monitored'} onClick={() => setGroup('monitored')} count={count('monitored')}>{t('Überwacht')}</Chip>
        <Chip active={group === 'other_lang'} onClick={() => setGroup('other_lang')} count={count('other_lang')}>{t('Andere Sprache')}</Chip>
        <Chip active={group === 'off'} onClick={() => setGroup('off')} count={count('off')}>{t('Abgeschaltet')}</Chip>
        <Chip active={group === 'all'} onClick={() => setGroup('all')} count={count('all')}>{t('Alle')}</Chip>
        {langs.length > 1 && <>
          <span className="mx-1 h-6 w-px bg-line" aria-hidden />
          <Chip active={lang === 'all'} onClick={() => setLang('all')}>{t('Alle Sprachen')}</Chip>
          {langs.map(l => <Chip key={l} active={lang === l} onClick={() => setLang(l)}>{langName(l)}</Chip>)}
        </>}
        <input type="search" value={q} onChange={e => { setQ(e.target.value); setShown(STEP) }} placeholder={t('Titel, Serie oder Autor')} aria-label={t('Fehlende Bände durchsuchen')}
          className="h-9 w-full rounded-lg border border-line bg-bg px-3 text-sm sm:w-auto sm:min-w-0 sm:flex-1 sm:max-w-xs" />
      </div>
      {error && !data ? <ErrorBox message={error} onRetry={reload} /> : loading && !data ? <div className="skeleton h-64 rounded-2xl" />
        : list.length === 0 ? <Empty title={t('Nichts fehlt')} text={needle ? t('Kein fehlender Band passt zur Suche.') : group !== 'monitored' ? t('In dieser Auswahl fehlt kein erschienener Band.') : t('Alle erschienenen Bände der überwachten Serien sind vorhanden oder unterwegs. Die Serien werden alle sechs Stunden bei Audible geprüft.')} />
        : <>
          <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
            {list.slice(0, shown).map(e => (
              <li key={e.id} className="flex flex-wrap items-center gap-3 p-3">
                {/* Handy: Titelzeile über die ganze Breite, Knöpfe darunter; ab sm alles in einer Zeile */}
                <Link to={`/serie/${e.series_id}`} className="flex min-w-0 basis-full items-center gap-3 sm:basis-0 sm:flex-1">
                  <Cover src={e.cover} alt="" className="h-14 w-14 shrink-0 rounded-lg opacity-80 saturate-50" />
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 text-xs text-muted"><LangTag lang={e.lang} /><span className="truncate">{e.series}{e.sequence ? t(', Band {{v0}}', { v0: e.sequence }) : ''}</span></p>
                    <p className="truncate text-[15px] font-semibold leading-snug">{e.title}</p>
                    <p className="truncate text-xs text-muted">{e.author}{e.group === 'other_lang' && <> · {t('Im Bestand auf {{v0}}', { v0: e.owned_langs.map(langWord).join(', ') })}</>}{e.group === 'off' && <> · {t('Abgeschaltet')}</>}{e.state === 'searching' && <> · {t('Sucht aktiv')}</>}{e.state === 'failed' && <> · {t('Fehlgeschlagen')}</>}{e.release_date && <span className="sm:hidden"> · {fmtDate(e.release_date)}</span>}</p>
                  </div>
                </Link>
                <p className="tabular hidden w-24 shrink-0 text-right text-sm text-muted sm:block">{e.release_date ? fmtDate(e.release_date) : ''}</p>
                <div className="flex flex-wrap gap-2 pl-[68px] sm:pl-0">
                  <AutoSearch e={e} />
                  {admin && <button type="button" onClick={() => setPick(e)} className={btn}><Search size={13} aria-hidden />{t('Suchen')}</button>}
                  {admin && (
                    <button type="button" onClick={() => ignore(e)} className={`${btn} text-muted`}
                      title={t('Zählt nicht mehr als fehlend und wird nicht gesucht, z. B. für Zwischenbände oder Ableger')}>
                      <EyeOff size={13} aria-hidden />{t('Ignorieren')}
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
          {list.length > shown && (
            <div className="mt-4 text-center">
              <button type="button" onClick={() => setShown(n => n + STEP)} className={btn}>{t('Weitere {{v0}} zeigen', { v0: Math.min(STEP, list.length - shown) })}</button>
            </div>
          )}
        </>}
      {pick && (
        <SearchDialog books={[{ id: pick.id, title: pick.title, sequence: pick.sequence } as Book]} initial={pick.id}
          onClose={() => setPick(null)} onStarted={reload} />
      )}
    </Page>
  )
}
