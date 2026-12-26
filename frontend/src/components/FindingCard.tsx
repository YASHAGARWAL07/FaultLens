import { Link } from "react-router-dom";
import type { Evidence, Finding } from "../types";
import { Badge, formatTime } from "./ui";

function EvidenceList({ title, items, empty }: { title: string; items: Evidence[]; empty: string }) {
  return (
    <div>
      <h3 className="mb-1 text-xs font-semibold text-slate-500">{title}</h3>
      {items.length ? (
        <ul className="space-y-1.5">
          {items.map((e, i) => (
            <li key={i} className="border-l-2 border-slate-200 pl-2 text-sm">
              {e.text}{e.observed_at && <span className="block text-xs text-slate-400">Observed {formatTime(e.observed_at)}</span>}
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-slate-500">{empty}</p>}
    </div>
  );
}

const List = ({ title, items, ordered }: { title: string; items: string[]; ordered?: boolean }) => {
  const Tag = ordered ? "ol" : "ul";
  return (
    <div>
      <h3 className="mb-1 text-xs font-semibold text-slate-500">{title}</h3>
      {items.length ? <Tag className={`${ordered ? "list-decimal" : "list-disc"} space-y-1 pl-5 text-sm`}>{items.map((t) => <li key={t} className="break-words">{t}</li>)}</Tag> : <p className="text-sm text-slate-500">None identified.</p>}
    </div>
  );
};

export function FindingCard({ finding }: { finding: Finding }) {
  const { body } = finding;
  return (
    <article className="rounded-lg border border-slate-200 bg-white">
      <header className="border-b border-slate-100 px-4 py-3">
        <p className="text-xs font-medium text-slate-500">Probable root cause (inferred)</p>
        <h2 className="text-base font-semibold text-navy">{finding.title}</h2>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Badge value={finding.status} /><Badge value={finding.confidence} text={`Evidence: ${finding.confidence}`} />
          <span>Rule {finding.rule_id}</span><span>First seen {formatTime(finding.first_seen_at)}</span>
          {finding.cleared_at && <span>Cleared {formatTime(finding.cleared_at)}</span>}
        </div>
      </header>
      <div className="grid gap-5 p-4 lg:grid-cols-2">
        <EvidenceList title="Supporting evidence (observed)" items={body.supporting} empty="None." />
        <div className="space-y-5">
          <EvidenceList title="Contradicting evidence" items={body.contradicting} empty="None observed. This does not prove the diagnosis." />
          <List title="Missing evidence" items={body.missing} />
        </div>
        <List title="Reasoning" items={body.reasoning} />
        <List title="Recommended verification steps (run manually)" items={body.recommendations} ordered />
      </div>
      <footer className="flex flex-wrap gap-x-4 gap-y-1 border-t border-slate-100 px-4 py-3 text-sm">
        <span className="text-slate-500">Related failures:</span>
        {body.affected_devices.map((d) => <Link key={d.id} className="text-accent hover:underline" to={`/devices/${d.id}`}>{d.name}</Link>)}
        {body.incident_ids.map((id) => <Link key={id} className="text-accent hover:underline" to={`/incidents?open=${id}`}>Incident #{id}</Link>)}
      </footer>
    </article>
  );
}
