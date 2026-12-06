import { useEffect, useRef, useState, type ReactElement } from 'react'
import { createPortal } from 'react-dom'
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import {
  ArrowDownToLine, BarChart3, Bell, CalendarDays, Check, ClipboardCheck, Compass, BookDashed, Hammer, Headphones, History, LayoutDashboard, LibraryBig, ListChecks, LogOut, Moon,
  PenLine, Plug, Settings, Sparkles, Star, Sun, Tags, Trophy, UserRound, Users, Wrench, type LucideIcon, Languages } from 'lucide-react'
import { api, clearCache, langHeaders, setContentLangs, useData } from './api'
import ReviewPage from './pages/ReviewPage'
import SeriesPage from './pages/SeriesPage'
import SeriesDetailPage from './pages/SeriesDetailPage'
import SinglesDetailPage from './pages/SinglesDetailPage'
import AuthorsPage from './pages/AuthorsPage'
import AuthorDetailPage from './pages/AuthorDetailPage'
import DiscoverPage from './pages/DiscoverPage'
import CalendarPage from './pages/CalendarPage'
import MissingPage from './pages/MissingPage'
import { AdminOverviewPage, AutomationPage, HistoryPage, ToolsPage } from './pages/AdminPage'
import StatsPage from './pages/StatsPage'
import ListeningPage from './pages/ListeningPage'
import WrappedPage from './pages/WrappedPage'
import SettingsPage, { AdminConnectionsPage, AdminUsersPage } from './pages/SettingsPage'
import LoginPage from './pages/LoginPage'
import { InvitePage } from './Invite'
import { AppGuidePage } from './AppGuide'
import NotificationsPage from './pages/NotificationsPage'
import RatingsPage from './pages/RatingsPage'
import ToReadPage from './pages/ToReadPage'
import HoerenPage from './pages/HoerenPage'
import SharePage from './pages/SharePage'
import PlayerHost from './player/host'
import { accountSettings } from './player/store'
import { DownloadsPage } from './player/offline'
import { Sheet } from './player/ui'
import { NotificationBell } from './Notifications'
import { SetupWizard, type SetupState } from './SetupWizard'
import { ALL_FEATURES, MeContext, setAudibleSites, useAdmin, useMe, type Feature, type Features, type Me } from './session'
import { Count, DialogHost, Empty, tabClass } from './ui'
import { setUiLang, t, UI_LANGS, uiLang } from './i18n'
import { syncPushLang } from './pushLang'
import { setDateTimeFormat } from './dates'
import { Logo } from './Logo'

type CountKey = 'review' | 'ratings' | 'notes'
type Counts = Record<CountKey, number> & { reviewUsers: number }
interface Item { to: string; label: string; icon: LucideIcon; count?: CountKey; also?: string[]; same?: string[]; feature?: Feature }
interface Area { key: string; label: string; icon: LucideIcon; items: Item[]; admin?: boolean; app?: boolean; feature?: Feature }

/** Bereiche nach Tätigkeit (Vorschlag 1 mit Seitenleiste). Jedes Register hat eine eigene Adresse. */
const AREAS: Area[] = [
  { key: 'hoeren', label: t('Hören'), icon: Headphones, feature: 'listen', items: [
    // To Read steht in der Übersicht, Bewerten und Weiterempfehlen erreicht man über die Knöpfe darunter
    { to: '/hoeren', label: t('Übersicht'), icon: Headphones, count: 'ratings', also: ['/stelle/', '/to-read'], same: ['/bewertungen'] },
  ] },
  { key: 'bibliothek', label: t('Bibliothek'), icon: LibraryBig, items: [
    { to: '/', label: t('Serien'), icon: LibraryBig, also: ['/serie/'] },
    { to: '/fehlend', label: t('Fehlend'), icon: BookDashed },
    { to: '/autoren', label: t('Autoren'), icon: Users, also: ['/autor/'], feature: 'authors' },
  ] },
  { key: 'entdecken', label: t('Entdecken'), icon: Compass, feature: 'discover', items: [
    { to: '/entdecken', label: t('Für dich'), icon: Sparkles },
    { to: '/entdecken/autoren', label: t('Von deinen Autoren'), icon: PenLine },
    { to: '/entdecken/toplisten', label: t('Toplisten'), icon: Trophy },
  ] },
  { key: 'neu', label: t('Neu'), icon: Bell, items: [
    { to: '/benachrichtigungen', label: t('Meldungen'), icon: Bell, count: 'notes' },
    { to: '/kalender', label: t('Kalender'), icon: CalendarDays },
  ] },
  { key: 'hoerverlauf', label: t('Hörverlauf'), icon: History, feature: 'history', items: [
    { to: '/hoerverlauf', label: t('Hörverlauf'), icon: History, also: ['/rueckblick'] },
  ] },
  // Handy/Tablet: über das Profilmenü
  { key: 'statistik', label: t('Statistik'), icon: BarChart3, feature: 'stats', items: [
    { to: '/statistik', label: t('Statistik'), icon: BarChart3 },
  ] },
  // Nur in der Android-App: Bücher auf dem Gerät
  { key: 'downloads', label: t('Downloads'), icon: ArrowDownToLine, app: true, feature: 'listen', items: [
    { to: '/downloads', label: t('Downloads'), icon: ArrowDownToLine },
  ] },
  // Nur über das Profilmenü erreichbar
  { key: 'bewertungen', label: t('Bewertungen'), icon: Star, feature: 'ratings', items: [
    { to: '/bewertungen/meine', label: t('Meine Bewertungen'), icon: Star },
    { to: '/bewertungen/tags', label: t('Topliste je Tag'), icon: Tags },
  ] },
  // Handy/Tablet: Schraubenschlüssel im Kopf statt eigenem Platz in der unteren Leiste
  { key: 'werkstatt', label: t('Verwaltung'), icon: Wrench, admin: true, items: [
    { to: '/verwaltung', label: t('Übersicht'), icon: LayoutDashboard },
    { to: '/pruefen', label: t('Prüfen'), icon: ClipboardCheck, count: 'review' },
    { to: '/verwaltung/automatik', label: t('Automatik'), icon: ListChecks, also: ['/aufgaben'] },
    { to: '/verwaltung/werkzeuge', label: t('Werkzeuge'), icon: Hammer },
    { to: '/verwaltung/benutzer', label: t('Benutzer & Einladungen'), icon: Users, feature: 'users' },
    { to: '/verwaltung/verbindungen', label: t('Verbindungen'), icon: Plug },
    { to: '/verwaltung/verlauf', label: t('Verlauf'), icon: History },
  ] },
]

/** In der Android-App (Brücke vorhanden) statt im Browser. */
const inApp = typeof window.ABWAndroid?.postMessage === 'function'

/** Untere Leiste (Handy/Tablet), «Hören» gross in der Mitte. «Neu» erreicht man über die Glocke, die Verwaltung über den Kopf.
 *  Rechts in der App «Downloads», im Browser «Statistik» (in der App über das Profilmenü). Sind Funktionen abgeschaltet,
 *  rückt «Neu» (Kalender) nach, damit die Leiste nicht fast leer ist. */
const BAR = ['bibliothek', 'entdecken', 'hoeren', 'hoerverlauf', inApp ? 'downloads' : 'statistik']
const MIDDLE = 'hoeren'

/** Bereiche und Register, die bei den eingeschalteten Funktionen und der Rolle übrig bleiben. */
function visibleAreas(features: Features, admin: boolean): Area[] {
  const on = (f?: Feature) => !f || features[f]
  return AREAS.filter(a => (admin || !a.admin) && (inApp || !a.app) && on(a.feature))
    .map(a => ({ ...a, items: a.items.filter(it => on(it.feature)) }))
    .filter(a => a.items.length > 0)
}

function barAreas(areas: Area[]): Area[] {
  const bar = BAR.map(k => areas.find(a => a.key === k)).filter((a): a is Area => !!a)
  const neu = areas.find(a => a.key === 'neu')
  if (bar.length < 4 && neu) bar.splice(1, 0, neu)
  return bar
}

const COUNT_LABEL: Record<CountKey, string> = { review: t('offene Entscheidungen und Trefferwahlen'), ratings: t('unbewertete Bücher'), notes: t('ungelesene Meldungen') }

/** Beim Laden ohne Adresse geöffnet (Startbildschirm, App): dann zuerst «Hören». */
let openedBare = window.location.pathname === '/' && !window.location.search

/** Zuletzt besuchtes Register je Bereich: ein Tipp auf den Bereich in der unteren Leiste führt dorthin zurück. */
const lastVisit: Record<string, string> = {}

const isOn = (it: Item, pathname: string) => pathname === it.to || !!it.same?.includes(pathname) || !!it.also?.some(p => pathname.startsWith(p))
const areaOf = (areas: Area[], pathname: string) => areas.find(a => a.items.some(it => isOn(it, pathname)))

/** Fragt, ob eine Anmeldung nötig ist; zeigt bis dahin nichts und danach Anmeldung oder Anwendung. */
export default function App() {
  const [signedIn, setSignedIn] = useState<boolean | null>(null)
  const [blocked, setBlocked] = useState<string | null>(null)
  const [setup, setSetup] = useState<SetupState | null>(null)
  const [me, setMe] = useState<Me>({ id: 1, user: null, role: 'admin', langs: ['en', 'de'], features: ALL_FEATURES })
  const check = () => fetch('/api/auth/state', { headers: langHeaders() }).then(async r => {
    if (r.status === 403) { setBlocked((await r.json()).detail ?? t('Kein Zugriff.')); return }
    const st = await r.json()
    setContentLangs(st.content_langs)
    if (st.authenticated && st.role !== 'user') fetch('/api/setup', { headers: langHeaders() }).then(r => r.ok ? r.json() : null).then(setSetup).catch(() => setSetup(null))
    if (st.authenticated) setDateTimeFormat(st.date_format, st.time_format)
    if (st.authenticated) accountSettings(st.player_settings)
    if (st.authenticated) setAudibleSites(st.audible_sites)
    if (st.authenticated) setMe({ id: st.id ?? 1, user: st.user ?? null, role: st.role === 'user' ? 'user' : 'admin', langs: st.langs?.length ? st.langs : ['en', 'de'], features: { ...ALL_FEATURES, ...st.features } })
    setSignedIn(st.authenticated)
  }).catch(() => setSignedIn(true))
  useEffect(() => {
    check()
    const out = () => setSignedIn(false)
    window.addEventListener('abw-unauthorized', out)
    // Einstellungen › Funktionen: Navigation neu aufbauen (bleibt im Assistenten, solange er nicht fertig ist)
    const again = () => { check() }
    window.addEventListener('abw-features', again)
    return () => { window.removeEventListener('abw-unauthorized', out); window.removeEventListener('abw-features', again) }
  }, [])
  const invite = window.location.pathname.match(/^\/einladung\/([\w-]+)$/)
  if (invite) return <InvitePage code={invite[1]} />
  if (window.location.pathname === '/app') return <AppGuidePage />
  if (blocked) return <main className="flex min-h-dvh items-center justify-center p-6"><p role="alert" className="max-w-md rounded-2xl border border-line bg-surface p-6 text-sm">{blocked}</p></main>
  if (signedIn === null) return <div className="min-h-dvh" aria-busy="true" />
  if (!signedIn) return <LoginPage onDone={check} />
  if (setup?.needed) return <MeContext.Provider value={me}><SetupWizard state={setup} onDone={() => { setSetup(null); check() }} /></MeContext.Provider>
  return <MeContext.Provider value={me}><Shell /></MeContext.Provider>
}

/** Prüfen zählt «Entscheiden» und «Treffer wählen» zusammen. */
function useCounts(admin: boolean, features: Features): Counts {
  const rc = useData<{ open: number; users?: number }>(admin ? '/review/count' : null, 20000).data
  const review = rc?.open ?? 0
  const ratings = useData<{ open: number }>(features.listen && features.ratings ? '/ratings/count' : null, 30000).data?.open ?? 0
  const notes = useData<{ unread: number }>('/notifications?limit=1', 30000).data?.unread ?? 0
  return { review, ratings, notes, reviewUsers: rc?.users ?? 0 }
}

function Shell() {
  const admin = useAdmin()
  const { features } = useMe()
  const { pathname } = useLocation()
  const counts = useCounts(admin, features)
  const areas = visibleAreas(features, admin)
  const area = areaOf(areas, pathname)
  useEffect(() => { if (area) lastVisit[area.key] = pathname }, [area, pathname])
  // Wer die App ohne Adresse öffnet, landet bei «Hören»; die Serien stehen weiter unter /
  const navigate = useNavigate()
  useEffect(() => { if (openedBare && features.listen && window.location.pathname === '/') navigate('/hoeren', { replace: true }); openedBare = false }, [navigate, features.listen])
  // Seite einer abgeschalteten Funktion: zurück zur Serienübersicht
  const gate = (f: Feature, el: ReactElement) => features[f] ? el : <Navigate to="/" replace />
  useEffect(() => { syncPushLang() }, [])
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme ?? 'dark')
  useEffect(() => {
    // Einstellungen › Darstellung schaltet über dieses Ereignis um
    const pick = (e: Event) => setTheme((e as CustomEvent<string>).detail)
    window.addEventListener('abw-theme', pick)
    return () => window.removeEventListener('abw-theme', pick)
  }, [])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('abw-theme', theme) } catch { /* Einstellung gilt dann nur für diese Sitzung */ }
  }, [theme])
  // Sperrt auf Handy/Tablet das Scrollen der ganzen Seite (index.css), sonst schiebt z. B. Scrollen mit zwei Fingern Kopf und Leiste weg
  useEffect(() => {
    document.documentElement.classList.add('abw-app')
    return () => document.documentElement.classList.remove('abw-app')
  }, [])
  return (
    // Handy/Tablet: nur der Inhalt scrollt, Kopf und untere Leiste stehen fest (sonst wandern sie mit der Adressleiste des Browsers).
    <div className="fixed inset-0 flex flex-col lg:static lg:block lg:min-h-dvh">
      <header className="z-30 shrink-0 border-b border-line bg-bg/90 backdrop-blur lg:sticky lg:top-0">
        <div className="flex h-[60px] items-center gap-2 px-4 sm:px-6">
          {/* Schmale Bildschirme und grosse Schrift: der Name kürzt sich, die Knöpfe rechts bleiben ganz sichtbar */}
          <NavLink to="/" className="mr-2 flex min-w-0 flex-1 items-center gap-2.5" aria-label={t('AudioBook Wizarrd, zur Serienübersicht')}>
            <Logo size={38} />
            <span className="truncate font-[family-name:var(--font-display)] text-lg font-bold tracking-tight">{t('AudioBook Wizarrd')}</span>
          </NavLink>
          <div className="flex shrink-0 items-center gap-2">
            {admin && <WorkshopLink counts={counts} on={area?.key === 'werkstatt'} />}
            <NotificationBell />
            <ProfileMenu theme={theme} setTheme={setTheme} />
          </div>
        </div>
      </header>
      <DialogHost />
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <SideBar areas={areas} counts={counts} />
        {area && area.items.length > 1 && <AreaTabs area={area} counts={counts} />}
        <div id="abw-scroll" className="min-h-0 min-w-0 flex-1 overflow-y-auto overscroll-contain lg:overflow-visible">
          <Routes>
            <Route path="/" element={<SeriesPage />} />
            <Route path="/serie/:id" element={<SeriesDetailPage />} />
            <Route path="/einzelbuecher/:key" element={<SinglesDetailPage />} />
            <Route path="/autoren" element={gate('authors', <AuthorsPage />)} />
            <Route path="/autor/:key" element={gate('authors', <AuthorDetailPage />)} />
            <Route path="/entdecken" element={gate('discover', <DiscoverPage tab="foryou" />)} />
            <Route path="/entdecken/autoren" element={gate('discover', <DiscoverPage tab="authors" />)} />
            <Route path="/entdecken/toplisten" element={gate('discover', <DiscoverPage tab="top" />)} />
            <Route path="/hoeren" element={gate('listen', <HoerenPage />)} />
            <Route path="/stelle/:token" element={gate('listen', <SharePage />)} />
            <Route path="/to-read" element={<Navigate to="/hoeren" replace />} />
            <Route path="/to-read/empfehlen" element={gate('listen', <ToReadPage />)} />
            <Route path="/bewertungen" element={gate('ratings', <RatingsPage tab="open" />)} />
            <Route path="/bewertungen/meine" element={gate('ratings', <RatingsPage tab="mine" />)} />
            <Route path="/bewertungen/tags" element={gate('ratings', <RatingsPage tab="tags" />)} />
            <Route path="/fehlend" element={<MissingPage />} />
            <Route path="/kalender" element={<CalendarPage />} />
            <Route path="/benachrichtigungen" element={<NotificationsPage />} />
            {admin && <Route path="/pruefen" element={<ReviewPage />} />}
            {admin && <Route path="/aufgaben" element={<Navigate to="/verwaltung/automatik" replace />} />}
            {admin && <Route path="/verwaltung" element={<AdminOverviewPage />} />}
            {admin && <Route path="/verwaltung/automatik" element={<AutomationPage />} />}
            {admin && <Route path="/verwaltung/werkzeuge" element={<ToolsPage />} />}
            {admin && <Route path="/verwaltung/benutzer" element={gate('users', <AdminUsersPage />)} />}
            {admin && <Route path="/verwaltung/verbindungen" element={<AdminConnectionsPage />} />}
            {admin && <Route path="/verwaltung/verlauf" element={<HistoryPage />} />}
            <Route path="/statistik" element={gate('stats', <StatsPage />)} />
            {inApp && <Route path="/downloads" element={gate('listen', <DownloadsPage />)} />}
            <Route path="/hoerverlauf" element={gate('history', <ListeningPage />)} />
            <Route path="/rueckblick" element={gate('history', <WrappedPage />)} />
            <Route path="/einstellungen" element={<SettingsPage />} />
            <Route path="/einstellungen/:section" element={<SettingsPage />} />
            <Route path="*" element={<div className="p-8"><Empty title={t('Seite nicht gefunden')} text={t('Diese Adresse gibt es nicht. Über die Navigation kommst du zurück.')} /></div>} />
          </Routes>
        </div>
      </div>
      {features.listen && <PlayerHost />}
      <BottomBar areas={areas} counts={counts} current={area?.key} />
    </div>
  )
}

function ItemCount({ k, counts }: { k: CountKey; counts: Counts }) {
  const users = k === 'review' ? counts.reviewUsers : 0
  return <Count n={counts[k]} tone={users > 0 ? 'user' : undefined}
    label={`${counts[k]} ${COUNT_LABEL[k]}${users > 0 ? t(', {{v0}} davon für Benutzer', { v0: users }) : ''}`} />
}

/** Desktop: Gruppen mit Überschrift, Zähler rechtsbündig (Vorschlag 3). */
function SideBar({ areas, counts }: { areas: Area[]; counts: Counts }) {
  const { pathname } = useLocation()
  return (
    <nav aria-label={t('Hauptnavigation')}
      className="sticky top-[60px] hidden h-[calc(100dvh-60px)] w-56 shrink-0 overflow-y-auto border-r border-line px-3 pb-4 pt-3 [scrollbar-width:thin] lg:block">
      {areas.map(a => (
        <div key={a.key} className="mb-3">
          <h2 className="px-3 pb-1 font-[family-name:var(--font-sans)] text-[11px] font-semibold uppercase tracking-[0.08em] text-faint">{a.label}</h2>
          <ul>
            {a.items.map(it => {
              const on = isOn(it, pathname)
              const Icon = it.icon
              return (
                <li key={it.to}>
                  <Link to={it.to} aria-current={on ? 'page' : undefined}
                    className={`flex min-h-8 items-center gap-2.5 rounded-lg px-3 text-sm font-medium transition-colors duration-150 ${
                      on ? 'bg-surface-2 text-text' : 'text-muted hover:bg-surface hover:text-text'}`}>
                    <Icon size={16} aria-hidden className={on ? 'text-accent' : ''} />
                    <span className="flex-1 truncate">{it.label}</span>
                    {it.count && <ItemCount k={it.count} counts={counts} />}
                  </Link>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}

/** Handy/Tablet: Register des aktuellen Bereichs unter dem Kopf. */
function AreaTabs({ area, counts }: { area: Area; counts: Counts }) {
  const { pathname } = useLocation()
  return (
    <nav aria-label={area.label} className="flex shrink-0 gap-5 overflow-x-auto border-b border-line bg-bg px-4 [scrollbar-width:none] sm:px-6 lg:hidden">
      {area.items.map(it => {
        const on = isOn(it, pathname)
        return (
          <Link key={it.to} to={it.to} aria-current={on ? 'page' : undefined} className={tabClass(on)}>
            {it.label}
            {it.count && <ItemCount k={it.count} counts={counts} />}
          </Link>
        )
      })}
    </nav>
  )
}

/** Untere Leiste für Handy und Tablet: fünf Bereiche, «Hören» in der Mitte etwas grösser. */
function BottomBar({ areas, counts, current }: { areas: Area[]; counts: Counts; current?: string }) {
  const bar = barAreas(areas)
  return (
    <nav aria-label={t('Bereiche')} className="z-30 flex shrink-0 border-t border-line bg-bg/95 backdrop-blur lg:hidden">
      {bar.map(a => {
        const Icon = a.icon
        const n = a.items.reduce((s, it) => s + (it.count ? counts[it.count] : 0), 0)
        const on = current === a.key
        const big = a.key === MIDDLE
        return (
          <Link key={a.key} to={on ? a.items[0].to : lastVisit[a.key] ?? a.items[0].to} aria-current={on ? 'page' : undefined}
            title={a.label}
            className={`relative flex min-h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 px-0.5 text-[11px] transition-colors duration-150 ${big ? 'font-semibold' : 'font-medium'} ${
              on ? 'text-accent' : big ? 'text-text' : 'text-muted hover:text-text'}`}>
            {/* «Hören» als flache Pille in der Leiste, nicht herausgehoben */}
            <span className={`relative ${big ? `grid h-8 w-16 place-items-center rounded-full transition-colors ${on ? 'bg-accent-strong text-on-accent' : 'bg-surface-2'}` : ''}`}>
              <Icon size={big ? 24 : 22} aria-hidden />
              {n > 0 && <span className={`absolute ${big ? '-right-2 -top-1.5' : '-right-3.5 -top-1.5'}`}><Count n={n} /></span>}
            </span>
            {/* eine Zeile, auch bei langen Übersetzungen («Historique d'écoute»): sonst rutschen die Symbole aus der Reihe */}
            <span className="w-full truncate text-center">{a.label}</span>
          </Link>
        )
      })}
    </nav>
  )
}

/** Verwaltung als Schraubenschlüssel im Kopf, mit dem Zähler offener Entscheidungen. */
function WorkshopLink({ counts, on }: { counts: Counts; on: boolean }) {
  const n = counts.review
  return (
    <Link to={on ? '/verwaltung' : lastVisit.werkstatt ?? '/verwaltung'} aria-current={on ? 'page' : undefined}
      aria-label={n ? t('Verwaltung, {{v0}} offen', { v0: n }) : t('Verwaltung')} title={t('Verwaltung')}
      className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-lg transition-colors hover:bg-surface hover:text-text lg:hidden ${on ? 'text-accent' : 'text-muted'}`}>
      <Wrench size={18} aria-hidden />
      {n > 0 && <span className="absolute right-0.5 top-1"><Count n={n} tone={counts.reviewUsers > 0 ? 'user' : undefined} /></span>}
    </Link>
  )
}

/** Profilmenü oben rechts: Einstellungen, Design und Abmelden. */
function ProfileMenu({ theme, setTheme }: { theme: string; setTheme: (tx: string) => void }) {
  const me = useMe()
  const { stats, ratings } = me.features
  const { pathname } = useLocation()
  const [openAt, setOpenAt] = useState<string | null>(null)
  const [pickLang, setPickLang] = useState(false)
  const open = openAt === pathname
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpenAt(null) }
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpenAt(null) }
    document.addEventListener('mousedown', away); window.addEventListener('keydown', key)
    return () => { document.removeEventListener('mousedown', away); window.removeEventListener('keydown', key) }
  }, [open])
  const logout = async () => { await api('/auth/logout', { method: 'POST' }); clearCache(); window.location.reload() }
  const row = 'flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-left text-sm font-medium text-muted transition-colors hover:bg-surface-2 hover:text-text'
  return (
    <div ref={box} className="relative shrink-0">
      <button type="button" onClick={() => setOpenAt(open ? null : pathname)} aria-expanded={open} aria-haspopup="true"
        aria-label={t('Profil und Einstellungen')} title={t('Profil und Einstellungen')}
        className={`flex h-11 items-center gap-2 rounded-lg px-2.5 transition-colors hover:bg-surface hover:text-text ${pathname.startsWith('/einstellungen') ? 'text-accent' : 'text-muted'}`}>
        <UserRound size={18} aria-hidden />
        {me.user && <span className="hidden max-w-32 truncate text-sm font-medium sm:inline">{me.user}</span>}
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-12 z-40 w-60 rounded-2xl border border-line bg-surface p-2 shadow-2xl">
          {stats && <Link role="menuitem" to="/statistik" className={row}><BarChart3 size={17} aria-hidden />{t('Statistik')}</Link>}
          {ratings && <Link role="menuitem" to="/bewertungen/meine" className={row}><Star size={17} aria-hidden />{t('Meine Bewertungen')}</Link>}
          {ratings && <Link role="menuitem" to="/bewertungen/tags" className={row}><Tags size={17} aria-hidden />{t('Topliste je Tag')}</Link>}
          <Link role="menuitem" to="/einstellungen" className={row}><Settings size={17} aria-hidden />{t('Einstellungen')}</Link>
          <button role="menuitem" type="button" className={row} onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
            {theme === 'dark' ? <Sun size={17} aria-hidden /> : <Moon size={17} aria-hidden />}{theme === 'dark' ? t('Helles Design') : t('Dunkles Design')}
          </button>
          <button role="menuitem" type="button" aria-haspopup="dialog" className={row} onClick={() => { setOpenAt(null); setPickLang(true) }}>
            <Languages size={17} aria-hidden />{t('Sprache')}
            <span className="ml-auto truncate text-xs text-faint">{UI_LANGS.find(l => l.code === uiLang())?.name}</span>
          </button>
          {me.user && <button role="menuitem" type="button" className={row} onClick={logout}><LogOut size={17} aria-hidden />{t('Abmelden')}</button>}
          <p className="px-3 pb-1 pt-2 text-xs text-muted">AudioBook Wizarrd {__APP_VERSION__}</p>
        </div>
      )}
      {pickLang && createPortal(<LanguageSheet onClose={() => setPickLang(false)} />, document.body)}
    </div>
  )
}

/** Auswahl der Oberflächensprache als Blatt; jede Sprache steht in ihrer eigenen Schreibweise. */
function LanguageSheet({ onClose }: { onClose: () => void }) {
  const now = uiLang()
  return (
    <Sheet title={t('Sprache')} onClose={onClose}>
      <div role="radiogroup" aria-label={t('Sprache')} className="flex flex-col gap-1">
        {UI_LANGS.map(l => (
          <button key={l.code} type="button" role="radio" aria-checked={l.code === now} lang={l.code}
            onClick={() => (l.code === now ? onClose() : setUiLang(l.code))}
            className={`flex min-h-12 w-full items-center gap-3 rounded-lg px-3 text-left text-sm font-medium transition-colors hover:bg-surface-2 ${l.code === now ? 'text-accent' : 'text-text'}`}>
            {l.name}{l.code === now && <Check size={18} className="ml-auto" aria-hidden />}
          </button>
        ))}
      </div>
    </Sheet>
  )
}

