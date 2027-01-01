import { useMutation, useQuery } from '@tanstack/react-query'
import {
  Check,
  ClipboardCheck,
  Copy,
  Download,
  FileVideo,
  Flag,
  History,
  ShieldCheck,
} from 'lucide-react'
import { useState } from 'react'
import {
  type Catalog,
  type Detail,
  type Evidence,
  labels,
  type Session,
  statuses,
} from '../shared/display'
import { cache, day, evidenceUrl, media, read, stamp, submit, verifyMedia } from './client'

export function ErrorText({ value }: { value: unknown }) {
  if (!value) return null
  return (
    <p role="alert" className="problem">
      {value instanceof Error ? value.message : 'Local request failed'}
    </p>
  )
}

export function Review({
  catalog,
  selected,
  session,
  onReviewer,
}: {
  catalog: Catalog
  selected: Evidence
  session: Session
  onReviewer: () => void
}) {
  const [open, expand] = useState(false)
  const [copied, copy] = useState(false)
  const id = selected.id
  const query = useQuery({
    queryKey: ['details', catalog.batch, id],
    queryFn: ({ signal }) => read<Detail>(`events/${id}?batch=${catalog.batch}`, { signal }),
  })
  const entry = query.data?.event ?? selected
  const recording = catalog.recordings.find((r) => r.code === entry.code)
  const verify = useMutation({ mutationFn: () => verifyMedia(entry.clip) })
  const update = useMutation({
    mutationFn: (mark: 'confirmed' | 'flagged') =>
      submit(`events/${id}/review`, session, { batch: catalog.batch, revision: entry.revision, mark }),
    onSettled: async () => {
      await Promise.all([
        cache.invalidateQueries({ queryKey: ['details', catalog.batch, id] }),
        cache.invalidateQueries({ queryKey: ['events', catalog.batch] }),
      ])
    },
  })
  const link = evidenceUrl(catalog.batch, entry.id)
  const share = useMutation({
    mutationFn: () => navigator.clipboard.writeText(link),
    onSuccess: () => copy(true),
    onError: () => expand(true),
  })
  if (!recording) return null
  const timestamp = recording.startUtc + entry.atMs
  return (
    <div className="review">
      <div className="row review-head">
        <div>
          <div className="cross-title">
            <h2>{labels[entry.kind]} crossing</h2>
            <span className={`mark ${entry.mark}`}>
              <i />
              {statuses[entry.mark]}
            </span>
          </div>
          <p className="dateline">
            {day(timestamp)} · {stamp(timestamp)} UTC
          </p>
        </div>
        <div className="tools">
          <button type="button" className="subtle" onClick={() => share.mutate()}>
            {copied ? <ClipboardCheck /> : <Copy />}
            {copied ? 'Link copied' : 'Copy link'}
          </button>
          <a download={`crossing-${entry.id}.mp4`} className="subtle" href={media(entry.clip)}>
            <Download />
            Clip
          </a>
        </div>
      </div>
      <div className="details-grid">
        <div>
          <span>Source frame</span>
          <b>
            {entry.frame} <small>/ {recording.frames}</small>
          </b>
        </div>
        <div>
          <span>Track votes</span>
          <b>
            {entry.votes} <small>of {entry.samples} frames</small>
          </b>
        </div>
        <div>
          <span>Object size</span>
          <b>
            {entry.box[2]} × {entry.box[3]} <small>px</small>
          </b>
        </div>
        <div>
          <span>Event ID</span>
          <b>#{id.slice(0, 8)}</b>
        </div>
      </div>
      <div className="row review-actions">
        <button type="button" className="link" onClick={() => expand(!open)} aria-expanded={open}>
          <FileVideo />
          {open ? 'Hide file details' : 'File details & history'}
        </button>
        {session.role === 'viewer' ? (
          <button type="button" className="subtle" onClick={onReviewer}>
            Switch to reviewer
          </button>
        ) : (
          <div className="tools">
            <button
              type="button"
              className="subtle"
              disabled={entry.mark === 'flagged' || update.isPending || !query.data}
              onClick={() => update.mutate('flagged')}
            >
              <Flag />
              Flag
            </button>
            <button
              type="button"
              className="action"
              disabled={entry.mark === 'confirmed' || update.isPending || !query.data}
              onClick={() => update.mutate('confirmed')}
            >
              <Check />
              Confirm
            </button>
          </div>
        )}
      </div>
      <ErrorText value={query.error || update.error || verify.error} />
      {open && (
        <div className="audit">
          <h3>Evidence</h3>
          <p>
            {catalog.model.name} · {recording.condition} · {recording.fps} fps
          </p>
          <p>Votes show agreement among nearby observations. They are not calibrated probabilities.</p>
          <p>Review revision {entry.revision}. A decision changes the review status only.</p>
          {share.error && (
            <label>
              Viewer link
              <input readOnly value={link} onFocus={(e) => e.target.select()} />
            </label>
          )}
          <div className="digest">
            <b>SHA-256</b> <code>{entry.clip}</code>
          </div>
          <button
            type="button"
            className="subtle"
            onClick={() => verify.mutate()}
            disabled={verify.isPending}
          >
            <ShieldCheck />
            {verify.isPending ? 'Checking…' : 'Verify clip'}
          </button>
          {verify.data && (
            <span className="ok" role="status">
              Hash matches · {verify.data.toLocaleString('en-US')} bytes
            </span>
          )}
          <h3 className="history">
            <History /> Review history
          </h3>
          {!query.data?.history.length && <p>No review recorded.</p>}
          {query.data?.history.map((item) => (
            <p key={item.revision}>
              v{item.revision} · {statuses[item.mark]} · {new Date(item.changed).toISOString()} · Demo
              reviewer
            </p>
          ))}
        </div>
      )}
    </div>
  )
}
