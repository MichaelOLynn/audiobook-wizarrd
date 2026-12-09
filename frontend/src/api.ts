import { useCallback, useEffect, useRef, useState } from 'react'
import { locale, t, uiLang } from './i18n'
import { dateOrder, fmtTime, numDate } from './dates'

/** Inhaltssprache (je eine Bibliothek und ein Audible-Store): Kürzel wie «en» */
export type Lang = string
/** Inhaltssprache laut Server: Kürzel, deutscher Name (übersetzt mit t) und Muster für Bibliotheksnamen in Audiobookshelf */
export interface ContentLang { code: Lang; name: string; library: string }
// Grundstand, bis der Server seine Sprachen meldet (Anmeldestatus)
let content: ContentLang[] = [
  { code: 'en', name: 'Englisch', library: 'english|englisch|\\ben\\b' },
  { code: 'de', name: 'Deutsch', library: 'deutsch|german|\\bde\\b' },
  { code: 'fr', name: 'Französisch', library: 'fran[cç]ais|french|franz[oö]sisch|\\bfr\\b' },
]
/** Alle Inhaltssprachen, in der Reihenfolge des Servers */
export let ALL_LANGS: Lang[] = content.map(c => c.code)
export const contentLangs = (): ContentLang[] => content
export const setContentLangs = (ls?: ContentLang[]) => { if (ls?.length) { content = ls; ALL_LANGS = ls.map(c => c.code) } }
/** Sprache nach dem Namen einer Bibliothek in Audiobookshelf; ohne Hinweis Englisch */
export const guessLibLang = (name: string): Lang =>
  content.find(c => c.code !== 'en' && c.library && new RegExp(c.library, 'i').test(name))?.code ?? 'en'
/** Name einer Inhaltssprache in der Sprache der Oberfläche («Englisch», «Deutsch», «Französisch») */
export const langName = (l: string): string => { const c = content.find(x => x.code === l); return c ? t(c.name) : l.toUpperCase() }
/** Sprachname mitten im Satz: auf Französisch klein («en anglais»), auf Deutsch und Englisch wie langName */
export const langWord = (l: string): string => uiLang() === 'fr' ? langName(l).toLowerCase() : langName(l)
/** Sprachnamen als Aufzählung mit «oder»: «Englisch, Deutsch oder Französisch» */
export const langList = (ls: readonly string[]): string => {
  const names = ls.map(langWord)
  return names.length < 2 ? names.join('') : t('{{v0}} oder {{v1}}', { v0: names.slice(0, -1).join(', '), v1: names[names.length - 1] })
}
export type Flag = 'downloading' | 'review' | 'failed' | 'searching' | 'incomplete' | 'upcoming' | 'ended' | 'complete' | 'unknown' | 'single' | 'absent' | 'unmonitored'
export type BookState = 'owned' | 'upcoming' | 'missing' | 'downloading' | 'searching' | 'review' | 'failed' | 'ignored'

export interface Book {
  id: number; asin: string | null; title: string; full_title: string; also: { title: string; owned: boolean; abs_item_id: string | null }[]
  subtitle: string | null; author: string | null; narrator: string | null
  sequence: string | null; release_date: string | null; runtime_min: number | null; cover: string | null; state: BookState
  abs_item_id: string | null; size: number | null; num_files: number | null; progress: number | null; finished: boolean; epub: boolean
  ebook: { state: 'loading' | 'none' | 'error' | null; message: string | null } | null
  download: { state: string; progress: number | null; release_title: string; source: string } | null; status_from: 'abw' | null
  rating: { mine: number | null; skipped: boolean; others: { name: string; stars: number }[] } | null
  /** Band aus einem weiteren Katalog, weil Audible ihn nicht führt; date = Erscheinen als Buch (Hardcover) */
  source?: { key: string; name: string; url: string | null; date: string | null; out: boolean } | null
}
export interface Edition {
  id: number; lang: Lang; name: string; audible_asin: string | null; monitored: boolean; link_source: string
  synced_at: string | null; sync_error: string | null; owned: number; total: number; missing: number; upcoming: number
  next_release: string | null; flags: Flag[]; books?: Book[]
  /** Fassung innerhalb der Sprache: Sprecher oder «BBC-Hörspiel»; extra = zusätzliche Fassung neben der Hauptfassung */
  variant: string | null; extra: boolean; drama: boolean
}
export interface Series {
  id: number; name: string; author: string; author_key: string; cover: string | null; flags: Flag[]; primary: Flag; added_at: string
  next_release: string | null; missing: number; hours: number; hours_editions?: number; listened: number; owned: number; auto: boolean; ended?: boolean; editions: Edition[]
  rating: { avg: number; count: number; mine: number | null } | null
  /** Sortierschlüssel wie im Backend (ohne Artikel), damit Einzelbuch-Karten richtig einsortiert werden */
  sort?: string
}
/** Karte «Autor – Einzelbücher» in der Serienansicht: alle Einzelbücher ohne Serie eines Autors. */
export interface SingleGroup {
  key: string; name: string; sort: string; author: string; author_key: string; cover: string | null; flags: Flag[]; primary: Flag
  added_at: string; next_release: string | null; missing: number; hours: number; listened: number; owned: number; total: number
  langs: { lang: Lang; owned: number; total: number; upcoming: number }[]
  titles: string[]
  rating: { avg: number; count: number; mine: number | null } | null
}
export interface SingleDetail extends SingleGroup {
  books: (Book & { lang: Lang; added_by: string | null; added_at: string | null })[]; abs_url: string; can_mark?: CanMark
}
/** Genre und Tags je Karte der Serienansicht (Schlüssel: Serien-ID bzw. Schlüssel der Einzelbuch-Karte). */
export interface LibraryTags {
  series: Record<number, { genres: string[]; tags: string[] }>
  singles: Record<string, { genres: string[]; tags: string[] }>
}
export interface Candidate { series_asin: string; series_title: string; book_count: number; cover_url: string | null; likely?: boolean }
export interface CanMark { can: boolean; why: string | null }
export interface SeriesDetail extends Series { candidates: Partial<Record<Lang, Candidate[]>>; abs_url: string; can_mark?: CanMark }

/** Sprache und Datumsformat für Meldungen des Servers; auch für Anfragen, die nicht über api() laufen. */
export const langHeaders = (): Record<string, string> => ({ 'X-ABW-Lang': uiLang(), 'X-ABW-Date': dateOrder() })

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch('/api' + path, { headers: { 'Content-Type': 'application/json', ...langHeaders() }, ...init })
  if (r.status === 401 && !path.startsWith('/auth/')) { clearCache(); window.dispatchEvent(new Event('abw-unauthorized')) }
  if (!r.ok) {
    let detail = ''
    try { detail = (await r.json()).detail } catch { /* keine Fehlermeldung vom Server */ }
    throw new Error(detail || t('Der Server antwortet mit Fehler {{v0}}.', { v0: r.status }))
  }
  return r.json()
}

/** Lädt Daten, optional mit Auffrischen im Intervall. */
/** Zuletzt geladene Antwort auf diesem Gerät, damit Listen beim Öffnen sofort dastehen. */
const cacheKey = (path: string) => `abw-cache:${path}`
function cached<T>(path: string | null, on: boolean): T | null {
  if (!path || !on) return null
  try { const v = localStorage.getItem(cacheKey(path)); return v ? JSON.parse(v) as T : null } catch { return null }
}

/** Beim Abmelden: gespeicherte Antworten gehören zum bisherigen Benutzer. */
export function clearCache() {
  try { Object.keys(localStorage).filter(k => k.startsWith('abw-cache:')).forEach(k => localStorage.removeItem(k)) } catch { /* nichts gespeichert */ }
  // Auch den Vorrat des Service Workers für «Hören» ohne Netz
  navigator.serviceWorker?.controller?.postMessage({ type: 'clear' })
}

/** So lange wartet das Auffrischen im Intervall auf eine laufende Anfrage; danach gilt sie als hängengeblieben. */
const STALLED_MS = 120_000

/** Lädt `path` und bei `refreshMs` regelmässig neu, aber nicht, solange die vorige Anfrage noch läuft. Mit `cache` zeigt es zuerst die gespeicherte Antwort und ersetzt sie still. */
export function useData<T>(path: string | null, refreshMs = 0, cache = false) {
  const [data, setData] = useState<T | null>(() => cached<T>(path, cache))
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(() => !cached(path, cache))
  const current = useRef(path)
  const latest = useRef(0)  // Nummer der neusten Anfrage: nur ihre Antwort zählt
  const pending = useRef(new Map<number, { path: string; since: number }>())  // laufende Anfragen
  const load = useCallback(async (quiet = false) => {
    if (!path) return
    const id = ++latest.current
    const fresh = () => id === latest.current && current.current === path
    pending.current.set(id, { path, since: Date.now() })
    if (!quiet) setLoading(true)
    try {
      const d = await api<T>(path)
      if (fresh()) {
        setData(d); setError(null)
        if (cache) try { localStorage.setItem(cacheKey(path), JSON.stringify(d)) } catch { /* Speicher voll oder privat: dann ohne Zwischenspeicher */ }
      }
    } catch (e) {
      if (fresh()) setError((e as Error).message)
    } finally {
      pending.current.delete(id)
      if (id === latest.current) setLoading(false)
    }
  }, [path, cache])
  useEffect(() => {
    current.current = path
    const c = cached<T>(path, cache)
    setData(c); load(!!c)
  }, [path, cache, load])
  useEffect(() => {
    if (!refreshMs) return
    const busy = () => [...pending.current.values()].some(p => p.path === path && Date.now() - p.since < STALLED_MS)
    const tx = setInterval(() => { if (!document.hidden && !busy()) load(true) }, refreshMs)
    return () => clearInterval(tx)
  }, [refreshMs, load, path])
  return { data, error, loading, reload: () => load(true) }
}

/** Merkt sich die ersten Einträge einer Liste auf dem Gerät, damit die Seite beim nächsten Öffnen sofort Karten zeigt.
 *  Liefert den Stand vom letzten Mal; `list` ist null, solange die Liste noch lädt. */
export function useHead<T>(key: string, list: T[] | null, n = 24): T[] | null {
  const [head] = useState(() => cached<T[]>(`head:${key}`, true))
  useEffect(() => {
    if (!list) return
    try { localStorage.setItem(cacheKey(`head:${key}`), JSON.stringify(list.slice(0, n))) } catch { /* Speicher voll oder privat: dann ohne Vorschau */ }
  }, [key, list, n])
  return head
}

export const fmtDate = (d: string | null | undefined) =>
  d ? numDate(d.length > 10 ? new Date(d) : d) : t('Termin offen')
export const fmtDateTime = (d: string | null | undefined) =>
  d ? `${numDate(new Date(d), { year: false })} ${fmtTime(d)}` : '–'
export const fmtRuntime = (min: number | null | undefined) =>
  min ? `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, '0')} min` : '–'
/** Umfang einer Serie: «12 Bände · 140 h». */
export const fmtSeriesSize = (books: number | null | undefined, min: number | null | undefined) =>
  [books ? `${books} ${books === 1 ? t('Band') : t('Bände')}` : null, min ? `${Math.max(1, Math.round(min / 60))} h` : null].filter(Boolean).join(' · ')
export const fmtNum = (n: number) => n.toLocaleString(locale())
