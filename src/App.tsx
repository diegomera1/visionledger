import { useMutation, useQuery } from '@tanstack/react-query'
import {
  ArrowDownWideNarrow,
  Boxes,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock3,
  FileStack,
  Flag,
  FlaskConical,
  Frame,
  ScanLine,
  SearchX,
  SlidersHorizontal,
  UserRound,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  type Catalog,
  type Collection,
  type Evidence,
  kinds,
  labels,
  marks,
  type Session,
  statuses,
} from '../shared/display'
import { cache, evidenceUrl, media, read, seconds, submit } from './client'
import { Evaluation } from './Evaluation'
import { Player } from './Player'
import { ErrorText, Review } from './Review'

type View = { event: string; batch: string; page: 'events' | 'evaluation' }
function currentView(): View {
  const params = new URL(location.href).searchParams
  return {
    event: params.get('event') ?? '',
    batch: params.get('batch') ?? '',
    page: params.get('view') === 'evaluation' ? 'evaluation' : 'events',
  }
}
const blank = { code: '', kind: '', mark: '', time: '' }
const ranges = [0, 5, 10, 15]
function Explorer({
  catalog,
  session,
  ask,
  view,
  navigate,
}: {
  catalog: Catalog
  session: Session
  ask: () => void
  view: View
  navigate: (next: View, replace?: boolean) => void
}) {
  const [filters, change] = useState(blank)
  const params = new URLSearchParams({ batch: catalog.batch })
  if (filters.kind) params.set('kind', filters.kind)
  if (filters.code) params.set('code', filters.code)
  if (filters.mark) params.set('mark', filters.mark)
  if (filters.time !== '') {
    params.set('fromMs', String(Number(filters.time) * 1000))
    params.set('toMs', String((Number(filters.time) + 5) * 1000))
  }
  const key = params.toString()
  const query = useQuery({
    queryKey: ['events', catalog.batch, key],
    queryFn: ({ signal }) => read<Collection>(`events?${key}`, { signal }),
  })
  const rows = query.data?.events ?? []
  const selected = view.event ? rows.find((r) => r.id === view.event) : rows[0]
  const source = catalog.recordings.find((r) => r.code === selected?.code)
  const active = Object.values(filters).some(Boolean)
  function choose(row: Evidence) {
    navigate({ page: 'events', event: row.id, batch: catalog.batch })
    if (window.matchMedia('(max-width: 900px)').matches) {
      const el = document.getElementById('viewer')
      el?.focus({ preventScroll: true })
      el?.scrollIntoView({ block: 'start' })
    }
  }
  function filter(fields: typeof blank) {
    change(fields)
    navigate({ page: 'events', event: '', batch: catalog.batch }, true)
  }
  useEffect(() => {
    function clear() {
      change(blank)
    }
    window.addEventListener('popstate', clear)
    return () => window.removeEventListener('popstate', clear)
  }, [])
  return (
    <>
      <div className="row explorer-head">
        <div>
          <h1>Event explorer</h1>
          <p>
            {catalog.total} detected crossings <span>·</span> {catalog.recordings.length} synthetic
            recordings
          </p>
        </div>
        <div className="filters">
          <label>
            <FileStack />
            <select
              aria-label="Recording"
              value={filters.code}
              onChange={(e) => filter({ ...filters, code: e.target.value })}
            >
              <option value="">All recordings</option>
              {catalog.recordings.map((r) => (
                <option key={r.code} value={r.code}>
                  {r.title}
                </option>
              ))}
            </select>
            <ChevronDown />
          </label>
          <label>
            <Boxes />
            <select
              aria-label="Object type"
              value={filters.kind}
              onChange={(e) => filter({ ...filters, kind: e.target.value })}
            >
              <option value="">All objects</option>
              {kinds.map((k) => (
                <option key={k} value={k}>
                  {labels[k]}
                </option>
              ))}
            </select>
            <ChevronDown />
          </label>
          <label>
            <Clock3 />
            <select
              aria-label="Time window"
              value={filters.time}
              onChange={(e) => filter({ ...filters, time: e.target.value })}
            >
              <option value="">Any time</option>
              {ranges.map((s) => (
                <option value={s} key={s}>
                  {s} – {s + 5} sec
                </option>
              ))}
            </select>
            <ChevronDown />
          </label>
          <label>
            <SlidersHorizontal />
            <select
              aria-label="Review status"
              value={filters.mark}
              onChange={(e) => filter({ ...filters, mark: e.target.value })}
            >
              <option value="">All reviews</option>
              {marks.map((m) => (
                <option key={m} value={m}>
                  {statuses[m]}
                </option>
              ))}
            </select>
            <ChevronDown />
          </label>
        </div>
      </div>
      <ErrorText value={query.error} />
      <div className="layout">
        <aside className="panel list" aria-label="Filtered crossings">
          <div className="row list-head">
            <h2>
              <ArrowDownWideNarrow />
              Events <span>{query.isPending ? '…' : rows.length}</span>
            </h2>
            {active ? (
              <button className="link" type="button" onClick={() => filter(blank)}>
                Clear filters
              </button>
            ) : (
              <span className="mini">By source time</span>
            )}
          </div>
          <div className="events">
            {rows.map((r) => {
              const source = catalog.recordings.find((s) => s.code === r.code)
              return (
                <button
                  type="button"
                  className="event"
                  onClick={() => choose(r)}
                  aria-pressed={r.id === selected?.id}
                  key={r.id}
                >
                  <span className="thumb">
                    <img width="112" height="70" loading="lazy" src={media(r.still)} alt="" />
                  </span>
                  <span className="meta">
                    <b>
                      {labels[r.kind]}
                      {r.mark !== 'pending' && (
                        <span className={r.mark} title={statuses[r.mark]}>
                          {r.mark === 'confirmed' ? <CheckCircle2 /> : <Flag />}
                          <span className="sr-only">{statuses[r.mark]}</span>
                        </span>
                      )}
                    </b>
                    <small>{source?.title}</small>
                  </span>
                  <span className="when">{seconds(r.atMs)}</span>
                  <ChevronRight />
                </button>
              )
            })}
            {!query.isPending && !rows.length && <p className="no-rows">No matching events.</p>}
          </div>
        </aside>
        <article id="viewer" tabIndex={-1} className="panel viewer" aria-label="Evidence viewer">
          {source && selected ? (
            <>
              <Player
                key={selected.id}
                source={source}
                peakMs={selected.atMs}
                clip={selected}
                region={selected.box}
                kind={selected.kind}
              />
              <Review
                key={`record-${selected.id}`}
                catalog={catalog}
                selected={selected}
                session={session}
                onReviewer={ask}
              />
            </>
          ) : query.isPending ? (
            <p className="loading" role="status">
              Reading detections…
            </p>
          ) : (
            <div className="empty">
              <SearchX />
              <h2>{view.event ? 'Event outside this selection' : 'No matching crossings'}</h2>
              <p>
                {view.event
                  ? 'The exact event may be missing or excluded by the active filters.'
                  : 'Choose a wider time window or another object type.'}
              </p>
              <button type="button" className="subtle" onClick={() => filter(blank)}>
                Show all events
              </button>
            </div>
          )}
        </article>
      </div>
    </>
  )
}

export default function App() {
  const [view, setView] = useState(currentView)
  const identity = useQuery({
    queryKey: ['session'],
    queryFn: () => read<Session>('session'),
    staleTime: Infinity,
  })
  const session = identity.data
  const catalog = useQuery({
    queryKey: ['catalog', view.batch],
    queryFn: () =>
      read<Catalog>(`catalog${view.batch ? `?batch=${encodeURIComponent(view.batch)}` : ''}`),
    enabled: !!session,
    staleTime: Infinity,
  })
  const changeRole = useMutation({
    mutationFn: async () => {
      if (!session) throw Error('Open a local session first')
      return submit<Session>('session', session, {
        role: session.role === 'viewer' ? 'reviewer' : 'viewer',
      })
    },
    onSuccess: async (s) => {
      cache.setQueryData(['session'], s)
      await cache.invalidateQueries({
        predicate: (q) => ['details', 'events'].includes(String(q.queryKey[0])),
      })
    },
  })
  function navigate(next: View, replace = false) {
    const b = next.batch || catalog.data?.batch || ''
    if (catalog.data && catalog.data.batch === b) cache.setQueryData(['catalog', b], catalog.data)
    const url = new URL(next.event ? evidenceUrl(b, next.event) : '/', location.href)
    if (b) url.searchParams.set('batch', b)
    if (next.page === 'evaluation') url.searchParams.set('view', 'evaluation')
    if (url.href !== location.href) {
      if (replace) history.replaceState(null, '', url)
      else history.pushState(null, '', url)
    }
    setView({ ...next, batch: b })
  }
  useEffect(() => {
    function pop() {
      setView(currentView())
    }
    window.addEventListener('popstate', pop)
    return () => window.removeEventListener('popstate', pop)
  }, [])
  const error = catalog.error || identity.error
  return (
    <>
      <a href="#content" className="skip">
        Skip to evidence
      </a>
      <header>
        <div className="wrap row">
          <span className="brand">
            <img src="/mark.svg" alt="" width="35" height="35" />
            VisionLedger
          </span>
          <nav aria-label="Workspace">
            <button
              type="button"
              onClick={() => navigate({ ...view, page: 'events' })}
              aria-current={view.page === 'events' ? 'page' : undefined}
            >
              <ScanLine />
              Events
            </button>
            <button
              type="button"
              onClick={() => navigate({ ...view, page: 'evaluation' })}
              aria-current={view.page === 'evaluation' ? 'page' : undefined}
            >
              <FlaskConical />
              Evaluation
            </button>
          </nav>
          <div className="account">
            <span className="local">
              <i />
              Local dataset
            </span>
            {session && (
              <label>
                <UserRound />
                <select
                  disabled={changeRole.isPending}
                  value={session.role}
                  onChange={() => changeRole.mutate()}
                  aria-label="Demo role"
                >
                  <option value="viewer">Viewer</option>
                  <option value="reviewer">Reviewer</option>
                </select>
                <ChevronDown />
              </label>
            )}
          </div>
        </div>
      </header>
      <main id="content" className="wrap">
        <ErrorText value={error || changeRole.error} />
        {error ? (
          <a className="link" href="/">
            Return to the current catalog
          </a>
        ) : session && catalog.data ? (
          view.page === 'evaluation' ? (
            <Evaluation catalog={catalog.data} />
          ) : (
            <Explorer
              catalog={catalog.data}
              session={session}
              ask={() => changeRole.mutate()}
              view={view}
              navigate={navigate}
            />
          )
        ) : (
          <p className="loading" role="status">
            Opening local catalog…
          </p>
        )}
        <footer className="row">
          <span>
            <Frame /> Synthetic material only · No personal footage
          </span>
          <span>Local analysis · OpenCV {catalog.data?.model.opencv}</span>
        </footer>
      </main>
    </>
  )
}
