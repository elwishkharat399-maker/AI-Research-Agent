import {
  Brain,
  Search,
  ScanText,
  Layers,
  FilePenLine,
  Check,
  LoaderCircle,
  Clock3,
  AlertCircle,
} from "lucide-react";
const steps = [
  {
    stages: ["Understand", "Plan"],
    title: "Understanding & planning",
    icon: Brain,
  },
  {
    stages: ["Search", "Retrieve"],
    title: "Searching & collecting evidence",
    icon: Search,
  },
  { stages: ["Analyze"], title: "Analyzing sources", icon: ScanText },
  { stages: ["Synthesize"], title: "Comparing findings", icon: Layers },
  {
    stages: ["Report", "Complete"],
    title: "Generating the report",
    icon: FilePenLine,
  },
];
export default function Progress({ session }) {
  const events = session.events || [];
  const last = [...events].reverse().find((e) => steps.some((step) => step.stages.includes(e.stage)));
  const current = steps.findIndex((s) => s.stages.includes(last?.stage));
  const done = session.status === "completed";
  const failed = session.status === "failed";
  return (
    <section className="progress-panel">
      <div className="section-heading">
        <span className="live-dot" />
        <h2>
          {done
            ? "Research activity"
            : failed
              ? "Research stopped"
              : session.status === "queued"
                ? "Waiting for a research worker"
                : "Your agent is researching"}
        </h2>
        <span className="muted text-xs">Actual backend activity</span>
      </div>
      <div className="progress-steps">
        {steps.map((step, i) => (
          <div
            className={`progress-step ${done || i < current ? "done" : i === current ? "active" : ""}`}
            key={step.title}
          >
            <span>
              {done || i < current ? (
                <Check size={17} />
              ) : i === current ? (
                failed ? (
                  <AlertCircle size={17} />
                ) : (
                  <LoaderCircle className="spin" size={17} />
                )
              ) : (
                <step.icon size={17} />
              )}
            </span>
            <strong>{step.title}</strong>
          </div>
        ))}
      </div>
      {session.plan && (
        <div className="plan-box">
          <span className="eyebrow">Research plan</span>
          <p>{session.plan.objective}</p>
          <ul>
            {session.plan.queries.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="activity-log" aria-live="polite">
        {events.length ? (
          events.map((event, i) => (
            <div key={i}>
              <span className="event-number">
                {String(i + 1).padStart(2, "0")}
              </span>
              <span className={`event-stage ${event.stage.toLowerCase()}`}>
                {event.stage}
              </span>
              <p>{event.detail}</p>
              <time>
                {event.at
                  ? new Date(event.at).toLocaleTimeString([], {
                      hour: "2-digit",
                      minute: "2-digit",
                      second: "2-digit",
                    })
                  : ""}
              </time>
            </div>
          ))
        ) : (
          <p className="muted">
            <Clock3 size={15} /> Job accepted. Activity will appear when the
            worker begins.
          </p>
        )}
      </div>
    </section>
  );
}
