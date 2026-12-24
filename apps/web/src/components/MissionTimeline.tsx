import { useMemo } from "react";
import type { Deadline } from "../api";
import { buildFourteenDayHorizon, formatShortCode, getCourseColor } from "../utils/academic";

interface MissionTimelineProps {
  deadlines: Deadline[];
  onSelectDeadlineDay?: () => void;
}

export function MissionTimeline({ deadlines, onSelectDeadlineDay }: MissionTimelineProps) {
  const days = useMemo(() => buildFourteenDayHorizon(deadlines), [deadlines]);
  const totalInHorizon = days.reduce((acc, d) => acc + d.deadlines.length, 0);

  return (
    <section className="panel timeline-panel" aria-label="14-day deadline horizon">
      <div className="timeline-head">
        <div className="timeline-title-group">
          <span className="section-title">14-Day Horizon</span>
          <span className="timeline-range mono">
            {days[0]?.monthShort} {days[0]?.dayNum} — {days[13]?.monthShort} {days[13]?.dayNum}
          </span>
        </div>
        <span className="timeline-summary tabular">
          {totalInHorizon === 0
            ? "Clear horizon"
            : `${totalInHorizon} ${totalInHorizon === 1 ? "deadline" : "deadlines"} scheduled`}
        </span>
      </div>

      <div className="timeline-grid">
        {days.map((day) => (
          <div
            key={day.dateKey}
            className={`timeline-day ${day.isToday ? "is-today" : ""} ${day.isWeekend ? "is-weekend" : ""} ${day.deadlines.length > 0 ? "has-items" : ""}`}
            onClick={day.deadlines.length > 0 ? onSelectDeadlineDay : undefined}
            title={
              day.deadlines.length > 0
                ? day.deadlines
                    .map((d) => `${formatShortCode(d.course_shortname) || "General"}: ${d.title}`)
                    .join("\n")
                : `${day.weekday} ${day.monthShort} ${day.dayNum} — No deadlines`
            }
          >
            <div className="timeline-dow">{day.isToday ? "TODAY" : day.weekday}</div>
            <div className="timeline-num tabular">{day.dayNum}</div>
            <div className="timeline-markers">
              {day.deadlines.slice(0, 3).map((d) => {
                const color = getCourseColor(d.course_shortname);
                return (
                  <span
                    key={d.id}
                    className="timeline-bar"
                    style={{ backgroundColor: color.hex }}
                  />
                );
              })}
              {day.deadlines.length > 3 && (
                <span className="timeline-more tabular">+{day.deadlines.length - 3}</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
