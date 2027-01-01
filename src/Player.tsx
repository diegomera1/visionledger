import { CircleAlert, Crosshair, Film, Focus, Pause, Play, RotateCcw, Scan } from 'lucide-react'
import { useRef, useState } from 'react'
import { type Detection, labels, type Recording } from '../shared/display'
import { media, seconds } from './client'

type Clip = { still: string; clip: string; fromMs: number; toMs: number }
type Props = {
  source: Recording
  region: number[]
  kind: Detection['kind']
  peakMs: number
  clip?: Clip
  annotation?: boolean
}

export function Player(props: Props) {
  const [full, setFull] = useState(!props.clip)
  const [show, setShow] = useState(true)
  return (
    <div className="player">
      <div className="row playerhead">
        <div className="source-name">
          <Film />
          {props.source.title}
        </div>
        {props.clip && (
          <div className="choices">
            <button type="button" aria-pressed={!full} onClick={() => setFull(false)}>
              Event clip
            </button>
            <button type="button" aria-pressed={full} onClick={() => setFull(true)}>
              Full recording
            </button>
          </div>
        )}
      </div>
      <Transport
        key={full ? 'full' : 'clip'}
        {...props}
        full={full}
        show={show}
        onShow={() => setShow(!show)}
      />
    </div>
  )
}

function Transport({
  source,
  region,
  kind,
  peakMs,
  clip,
  annotation,
  full,
  show,
  onShow,
}: Props & { full: boolean; show: boolean; onShow: () => void }) {
  const video = useRef<HTMLVideoElement>(null)
  const [ready, setReady] = useState(false)
  const [playing, play] = useState(false)
  const [fault, setFault] = useState(false)
  const [ended, finish] = useState(false)
  const useClip = clip && !full
  const start = useClip ? clip.fromMs : 0
  const end = useClip ? clip.toMs : source.durationMs
  const length = end - start
  const peak = peakMs - start
  const [time, at] = useState(peak)
  const [seeked, setSeeked] = useState(false)
  const anchor = Math.abs(peak - time) < 25
  const [x = 0, y = 0, w = 0, h = 0] = region
  const label = labels[kind]
  function seek(to: number, pause = true) {
    const v = video.current
    if (!ready || !v) return
    if (pause) v.pause()
    finish(false)
    v.currentTime = Math.max(0, Math.min(length - 1, to)) / 1000
    at(Math.round(v.currentTime * 1000))
  }
  function toggle() {
    const v = video.current
    if (!v || !ready) return
    if (!v.paused) {
      v.pause()
      return
    }
    if (ended || anchor) seek(useClip ? 0 : Math.max(0, peak - 1500), false)
    v.play().catch(() => setFault(true))
  }
  const style = {
    left: `${(x / source.width) * 100}%`,
    top: `${(y / source.height) * 100}%`,
    width: `${(w / source.width) * 100}%`,
    height: `${(h / source.height) * 100}%`,
  }
  return (
    <>
      <div className="screen">
        <video
          ref={video}
          muted
          playsInline
          preload="auto"
          poster={clip ? media(clip.still) : undefined}
          aria-label={`${label} crossing in ${source.title} at ${seconds(peakMs)}. Silent synthetic recording.`}
          src={media(useClip ? clip.clip : source.source)}
          onLoadedMetadata={(e) => {
            e.currentTarget.currentTime = peak / 1000
            setReady(true)
          }}
          onSeeked={(e) => {
            at(Math.round(e.currentTarget.currentTime * 1000))
            setSeeked(true)
          }}
          onPlay={() => play(true)}
          onPause={(e) => {
            play(false)
            at(Math.round(e.currentTarget.currentTime * 1000))
          }}
          onTimeUpdate={(e) => at(Math.round(e.currentTarget.currentTime * 1000))}
          onEnded={() => {
            play(false)
            finish(true)
          }}
          onError={() => setFault(true)}
        />
        {!playing && anchor && show && !fault && seeked && (
          <div style={style} className={`detection ${annotation ? 'annotation' : ''}`}>
            <span>
              <Focus />
              {label}
              {annotation ? ' · label' : ''}
            </span>
          </div>
        )}
        <div className="synthetic">Synthetic</div>
        <div className="timecode">{seconds(start + time)}</div>
        {fault && (
          <div className="offline" role="alert">
            <CircleAlert />
            Unable to read this video. Select another clip or reload.
          </div>
        )}
      </div>
      <div className="transport">
        <button
          type="button"
          className="play icon"
          disabled={fault || !ready}
          onClick={toggle}
          aria-label={playing ? 'Pause' : ended ? 'Replay' : 'Play'}
        >
          {playing ? <Pause /> : ended ? <RotateCcw /> : <Play />}
        </button>
        <span className="counter">
          {seconds(time)} <span>/ {seconds(length)}</span>
        </span>
        <label className="scrub">
          <input
            type="range"
            aria-label="Playback position"
            min="0"
            max={length}
            step={1000 / source.fps}
            value={Math.round(time / 50) * 50}
            disabled={!ready || fault}
            onChange={(e) => seek(e.target.valueAsNumber)}
            aria-valuetext={seconds(time)}
          />
          <i style={{ left: `${(peak / length) * 100}%` }} />
        </label>
        <button
          className="icon"
          type="button"
          title="Jump to event frame"
          aria-label="Jump to event frame"
          disabled={fault || !ready}
          onClick={() => seek(peak)}
        >
          <Crosshair />
        </button>
        <button
          className="icon"
          type="button"
          aria-pressed={show}
          title="Show box on event frame"
          aria-label="Show box on event frame"
          onClick={onShow}
        >
          <Scan />
        </button>
      </div>
    </>
  )
}
