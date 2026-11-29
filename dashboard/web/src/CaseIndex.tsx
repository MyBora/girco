import { useMemo, useRef, useState } from "react";
import type { Snapshot } from "./types";
import { Icon } from "./ui";

const fold = (s: string) => s.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replace(/ı/g, "i");

export function CaseIndex({ s, selected, onSelect }: { s: Snapshot; selected: string | null; onSelect: (id: string | null) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const files = useMemo(() => {
    const rows = new Map(s.crm?.rows.map(row => [row.lead_id, row]));
    return s.leads.map(lead => {
      const row = rows.get(lead.lead_id);
      const state = row?.order?.state === "pending_approval" ? "Awaiting approval"
        : row?.order?.state === "confirmed_mock" ? "Confirmed order"
        : lead.terminal || lead.stage.replace(/_/g, " ");
      return { id: lead.lead_id, name: lead.name ?? lead.lead_id, city: row?.city, state };
    });
  }, [s.leads, s.crm]);
  const visible = files.filter(f => fold([f.name, f.city, f.state, f.id].join(" ")).includes(fold(query.trim())));
  const pinned = files.find(f => f.id === selected);
  function choose(id: string | null) {
    dialog.current?.close();
    onSelect(id);
  }
  return <>
    <button type="button" className="file-trigger" aria-label="Choose customer file" aria-haspopup="dialog" onClick={() => {
      setQuery(""); dialog.current?.showModal(); search.current?.focus();
    }}>
      <span className="file-trigger-caption">Customer file</span><span>{pinned?.name ?? selected ?? "Latest activity"}</span><i aria-hidden="true" />
    </button>
    <dialog ref={dialog} aria-labelledby="file-index-title" className="file-index" onClick={e => {
      if (e.target === dialog.current) dialog.current?.close();
    }}>
      <div className="file-index-sheet">
        <header><h2 id="file-index-title">Customer files</h2><button type="button" aria-label="Close customer files" onClick={() => dialog.current?.close()}><Icon.x size={18} /></button></header>
        <input ref={search} type="search" aria-label="Search customer files" placeholder="Search name, city or outcome" onKeyDown={e => {
          if (e.key === "Enter" && !e.nativeEvent.isComposing && visible.length === 1) choose(visible[0].id);
        }} value={query} onChange={e => setQuery(e.target.value)} />
        <div className="file-results">
          {!query.trim() && <button className="follow-file" onClick={() => choose(null)}>Follow latest activity <Icon.arrow size={14}/></button>}
          {visible.map(f => <button key={f.id} className="file-row" onClick={() => choose(f.id)} aria-current={selected === f.id ? "true" : undefined}>
            <span className="file-person">{f.name}<small>{f.city ?? f.id}</small></span><span className="file-state">{f.state}</span>
          </button>)}
          {!visible.length && <p role="status">No matching customer files.</p>}
        </div>
      </div>
    </dialog>
  </>;
}
