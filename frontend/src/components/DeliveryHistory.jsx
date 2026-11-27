import React, { useState } from "react";
import { History, Pencil, Trash2, Check, X } from "lucide-react";
import { toast } from "sonner";
import { api, formatApiError } from "../lib/api";
import { Input } from "./ui/input";
import { Button } from "./ui/button";

const L = {
  de: { title: "Lieferhistorie", edit: "Datum ändern", del: "Löschen", saved: "Datum aktualisiert", deleted: "Lieferung gelöscht",
    confirm: (no) => `Lieferung ${no} wirklich löschen? Die Positionen werden wieder als offen markiert.` },
  tr: { title: "Gönderim Geçmişi", edit: "Tarihi düzelt", del: "Sil", saved: "Tarih güncellendi", deleted: "Gönderim silindi",
    confirm: (no) => `${no} gönderimini silmek istediğinize emin misiniz? Ürünler tekrar bekliyor olarak görünecek.` },
};

const toDay = (iso) => (iso || "").slice(0, 10);

export const DeliveryHistory = ({ quote, lang, onChanged }) => {
  const x = L[lang] || L.tr;
  const [editing, setEditing] = useState(null);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);

  const titles = Object.fromEntries((quote.items || []).map((it) => [it.line_id, it.title]));
  const groups = [];
  (quote.delivery_log || []).forEach((e) => {
    let g = groups.find((gr) => gr.no === e.delivery_no);
    if (!g) { g = { no: e.delivery_no, at: e.at, lines: [] }; groups.push(g); }
    g.lines.push(titles[e.line_id] || "-");
  });
  if (!groups.length) return null;

  const fmt = (iso) => new Date(iso).toLocaleDateString(lang === "tr" ? "tr-TR" : "de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
  const short = (no) => (no || "").split("-").pop();

  const run = async (fn, msg) => {
    setBusy(true);
    try { await fn(); toast.success(msg); setEditing(null); await onChanged(); }
    catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };
  const save = (no) => run(() => api.put(`/quotes/${quote.id}/deliveries/${encodeURIComponent(no)}`, { date: value }), x.saved);
  const remove = (no) => { if (window.confirm(x.confirm(short(no)))) run(() => api.delete(`/quotes/${quote.id}/deliveries/${encodeURIComponent(no)}`), x.deleted); };

  return (
    <div className="bg-white border border-zinc-200 p-5" data-testid="delivery-history-card">
      <div className="text-[10px] uppercase tracking-wider text-zinc-400 font-semibold mb-3 flex items-center gap-1.5"><History size={13} className="text-brand" />{x.title}</div>
      <div className="space-y-3">
        {groups.map((g) => (
          <div key={g.no} className="border-b border-zinc-100 last:border-0 pb-3 last:pb-0" data-testid={`delivery-history-${short(g.no)}`}>
            <div className="flex items-center justify-between gap-2">
              <div className="text-sm font-semibold text-zinc-900"><span className="font-mono text-brand mr-2">{short(g.no)}</span>
                {editing !== g.no && <span data-testid={`delivery-history-date-${short(g.no)}`}>{fmt(g.at)}</span>}
              </div>
              {editing !== g.no && (
                <div className="flex items-center gap-1 shrink-0">
                  <button type="button" title={x.edit} onClick={() => { setEditing(g.no); setValue(toDay(g.at)); }} className="p-1.5 rounded hover:bg-zinc-100 text-zinc-500" data-testid={`delivery-history-edit-${short(g.no)}`}><Pencil size={13} /></button>
                  <button type="button" title={x.del} disabled={busy} onClick={() => remove(g.no)} className="p-1.5 rounded hover:bg-red-50 text-red-500" data-testid={`delivery-history-delete-${short(g.no)}`}><Trash2 size={13} /></button>
                </div>
              )}
            </div>
            {editing === g.no && (
              <div className="flex items-center gap-1.5 mt-2">
                <Input type="date" lang={lang === "tr" ? "tr-TR" : "de-DE"} value={value} onChange={(e) => setValue(e.target.value)} className="h-8 flex-1" data-testid={`delivery-history-date-input-${short(g.no)}`} />
                <Button size="sm" disabled={busy || !value} onClick={() => save(g.no)} className="h-8 bg-brand hover:bg-brand-hover text-white" data-testid={`delivery-history-save-${short(g.no)}`}><Check size={14} /></Button>
                <Button size="sm" variant="outline" onClick={() => setEditing(null)} className="h-8" data-testid={`delivery-history-cancel-${short(g.no)}`}><X size={14} /></Button>
              </div>
            )}
            <ul className="mt-1.5 text-xs text-zinc-500 list-disc pl-4 space-y-0.5">
              {g.lines.map((t, i) => <li key={i} className="truncate">{t}</li>)}
            </ul>
          </div>
        ))}
      </div>
    </div>
  );
};
