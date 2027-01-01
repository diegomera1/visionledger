import { AlertTriangle, ChevronRight, FlaskConical, ScanLine } from 'lucide-react'
import { useState } from 'react'
import { type Catalog, labels } from '../shared/display'
import { seconds } from './client'
import { Player } from './Player'

function score(v: number | null) {
  return v === null ? 'N/A' : `${(v * 100).toLocaleString('en-US', { maximumFractionDigits: 1 })}%`
}
export function Evaluation({ catalog }: { catalog: Catalog }) {
  const [split, change] = useState('holdout')
  const [index, choose] = useState(0)
  const metric = catalog.metrics.find((c) => c.split === split)
  if (!metric) return null
  const miss = metric.missed[index]
  const source = catalog.recordings.find((r) => r.code === miss?.code)
  const n = catalog.recordings.filter((r) => r.split === split).length
  const count = metric.crossings
  return (
    <section className="evaluation">
      <div className="row eval-top">
        <div>
          <h1>Model evaluation</h1>
          <p>
            {catalog.model.name} · {catalog.model.trainingCrops} training crops · OpenCV{' '}
            {catalog.model.opencv}
          </p>
        </div>
        <div className="choices">
          {(['holdout', 'tuning'] as const).map((s) => (
            <button
              type="button"
              key={s}
              aria-pressed={s === split}
              onClick={() => {
                change(s)
                choose(0)
              }}
            >
              {s === 'holdout' ? 'Held-out clips' : 'Tuning clips'}
            </button>
          ))}
        </div>
      </div>
      <div className="scoreboard">
        <div>
          <span>Matched crossings</span>
          <strong>
            {count.truePositives}
            <small> / {count.truePositives + count.falseNegatives}</small>
          </strong>
        </div>
        <div>
          <span>Event precision</span>
          <strong>{score(count.precision)}</strong>
        </div>
        <div>
          <span>Event recall</span>
          <strong>{score(count.recall)}</strong>
        </div>
        <div>
          <span>Frame latency · p95</span>
          <strong>
            {metric.p95ms.toFixed(2)} <small>ms</small>
          </strong>
        </div>
      </div>
      <div className="eval-layout">
        <article className="panel failures">
          <div className="row failure-title">
            <h2>
              <AlertTriangle />
              Missed crossings
            </h2>
            <span>{count.falseNegatives}</span>
          </div>
          {miss && source ? (
            <>
              <Player
                key={`${source.code}-${miss.frame}`}
                source={source}
                region={miss.box}
                peakMs={miss.ms}
                kind={miss.kind}
                annotation
              />
              <p className="explain">
                The amber box comes from the simulator’s reference labels. These overlapping cartons did
                not produce matching events.
              </p>
              <div className="misses">
                {metric.missed.map((item, i) => (
                  <button
                    type="button"
                    key={item.code + item.frame}
                    aria-pressed={i === index}
                    onClick={() => choose(i)}
                  >
                    <span>
                      {labels[item.kind]} · Frame {item.frame}
                    </span>
                    <span>
                      {seconds(item.ms)} <ChevronRight />
                    </span>
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="no-misses">
              <ScanLine />
              <h3>No unmatched crossings in this set</h3>
              <p>
                Some individual frames were still missed. The held-out clips show the limit of the
                current detector.
              </p>
            </div>
          )}
        </article>
        <article className="panel method">
          <h2>
            <FlaskConical />
            Evaluation protocol
          </h2>
          <p>
            {n} synthetic recordings · {metric.frames.toLocaleString('en-US')} decoded frames.{' '}
            {split === 'holdout'
              ? 'These scenes were reserved until after tuning.'
              : 'Used to refine separation between close objects.'}
          </p>
          <table>
            <caption>One-to-one matches</caption>
            <thead>
              <tr>
                <th scope="col">Measure</th>
                <th scope="col">Crossings</th>
                <th scope="col">Frame boxes</th>
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ['Matched', 'truePositives'],
                  ['Extra', 'falsePositives'],
                  ['Missed', 'falseNegatives'],
                  ['Precision', 'precision'],
                  ['Recall', 'recall'],
                ] as const
              ).map(([title, key]) => (
                <tr key={key}>
                  <th scope="row">{title}</th>
                  {[metric.crossings, metric.frameDetection].map((v, i) => (
                    <td key={i === 0 ? 'events' : 'frames'}>
                      {key === 'precision' || key === 'recall' ? score(v[key]) : v[key]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <h3>What counts as a match</h3>
          <p>
            One prediction per label. The class must agree and the overlap between boxes must reach 0.50
            IoU. Event time allows ±250 ms. Frame checks require the same frame.
          </p>
          <h3>What the timer measures</h3>
          <p>
            Detection and classification per decoded frame took {metric.p50ms.toFixed(2)} ms at p50.
            Decoding, detection and tracking together took {metric.pipelineMs.toFixed(0)} ms across this
            subset. Clip extraction and network time are excluded.
          </p>
          <p className="caveat">
            Small, controlled scenes from one synthetic generator. These measurements cannot predict real
            warehouse accuracy.
          </p>
        </article>
      </div>
    </section>
  )
}
