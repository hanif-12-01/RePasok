"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { AddOrderForms } from "@/components/AddOrderForms";
import { ErrorNotice } from "@/components/Notice";
import { OrderPanel, orderState } from "@/components/OrderPanel";
import { ProtectedPage } from "@/components/ProtectedPage";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDate, formatDateTime, formatStore } from "@/lib/format";
import { useAction, useResource } from "@/lib/hooks";
import { ORDER_STATUS_LABELS } from "@/lib/labels";
import type {
  ItemList,
  Order,
  OrderStatus,
  ProposalListItem,
  SlotListItem,
  StoreItem,
} from "@/lib/types";

type Tab = "action" | "all";

const FILTERS = [
  { value: "all", label: "Semua status" },
  { value: "open", label: "Belum ada usulan" },
  { value: "proposal", label: "Dalam usulan" },
  { value: "blocked", label: "Belum bisa diubah" },
  { value: "locked", label: "Terkunci" },
] as const;

type Filter = (typeof FILTERS)[number]["value"];

function ArrivalCalendar({ orders, onSelect }: { orders: Order[]; onSelect: (id: string) => void }) {
  const dates = [...new Set(orders.map((o) => o.slot.eta_date))].sort();
  const stores = [...new Set(orders.map((o) => o.store_id))].sort();
  return (
    <div className="card calendar" role="region" aria-label="Kalender kedatangan" tabIndex={0}>
      <table>
        <caption className="sr-only">Tanggal tiba tiap toko</caption>
        <thead>
          <tr>
            <th scope="col">Toko</th>
            {dates.map((date) => (
              <th key={date} scope="col">
                {formatDate(date)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {stores.map((store) => (
            <tr key={store}>
              <th scope="row">{formatStore(store)}</th>
              {dates.map((date) => (
                <td key={date}>
                  {orders
                    .filter((o) => o.store_id === store && o.slot.eta_date === date)
                    .map((o) => (
                      <button key={o.id} type="button" className="parcel" onClick={() => onSelect(o.id)}>
                        {o.id}
                        <span className="sr-only">
                          {" "}
                          · {formatStore(store)} · {formatDate(date)}
                        </span>
                      </button>
                    ))}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Queue() {
  const router = useRouter();
  const orders = useResource<ItemList<Order>>("/orders");
  const slots = useResource<ItemList<SlotListItem>>("/slots");
  const stores = useResource<ItemList<StoreItem>>("/stores");
  const proposals = useResource<ItemList<ProposalListItem>>("/proposals");
  const [selected, setSelected] = useState<string | null>(null);
  const [chosenTab, setChosenTab] = useState<Tab | null>(null);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [calendar, setCalendar] = useState(false);
  const [adding, setAdding] = useState(false);
  const [instructions, setInstructions] = useState<Record<string, string>>({});
  const rows = useRef(new Map<string, HTMLButtonElement>());
  const panelHeading = useRef<HTMLHeadingElement>(null);
  const lastSelected = useRef<string | null>(null);

  async function reloadAll() {
    const results = await Promise.all([
      orders.reload(),
      slots.reload(),
      stores.reload(),
      proposals.reload(),
    ]);
    return results.every(Boolean);
  }
  const rowAction = useAction(reloadAll);

  // Fokus pindah ke rincian saat dibuka dan kembali ke barisnya saat ditutup.
  useEffect(() => {
    if (selected) panelHeading.current?.focus();
    else if (lastSelected.current) rows.current.get(lastSelected.current)?.focus();
    lastSelected.current = selected;
  }, [selected]);

  const items = orders.data?.items ?? [];
  const storeIds = stores.data?.items.map((s) => s.store_id) ?? [];
  const openProposal = (orderId: string) =>
    proposals.data?.items.find(
      ({ state, my_impact }) =>
        (state === "DRAFT" || state === "PENDING" || state === "READY") &&
        "orders" in my_impact &&
        my_impact.orders.some((row) => row.order_id === orderId)
    );
  // Tindakan distributor: mengirim draf atau mengesahkan usulan yang sudah disetujui.
  const needsAction = items.filter((order) => {
    const state = openProposal(order.id)?.state;
    return state === "DRAFT" || state === "READY";
  });
  const tab: Tab = chosenTab ?? (needsAction.length > 0 ? "action" : "all");
  const search = query.trim().toLowerCase();
  const visible = (tab === "action" ? needsAction : items).filter(
    (order) =>
      (filter === "all" || orderState(order, openProposal(order.id)).key === filter) &&
      (!search ||
        [order.id, order.sku, order.store_id, formatStore(order.store_id)].some((value) =>
          value.toLowerCase().includes(search)
        ))
  );
  const current = items.find((order) => order.id === selected) ?? null;
  const loading = orders.loading || slots.loading || stores.loading;
  // Tab bawaan bergantung pada daftar usulan, jadi daftar ditampilkan setelah keduanya ada.
  const ready = orders.data !== null && (proposals.data !== null || proposals.error !== null);

  function saveStatus(order: Order, status: OrderStatus) {
    void rowAction.run(
      `status:${order.id}`,
      async () => {
        await apiMutate("PATCH", `/orders/${encodeURIComponent(order.id)}`, {
          label_status: status,
          expected_revision: order.revision,
        });
        await reloadAll();
      },
      `Status pesanan ${order.id} diubah menjadi ${ORDER_STATUS_LABELS[status]}.`
    );
  }

  function startAnalysis(order: Order) {
    void rowAction.run(`analysis:${order.id}`, async () => {
      const job = await apiMutate<{ job_id: string }>("POST", "/analyses", {
        order_id: order.id,
        goal: instructions[order.id]?.trim() || APP_CONFIG.analysisGoal,
      });
      router.push(`/analisis/${encodeURIComponent(job.job_id)}`);
    });
  }

  return (
    <>
      <p className="muted">
        Pilih pesanan untuk melihat rincian, mencari jadwal aman, atau menindaklanjuti usulan.
      </p>
      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Tampilan daftar">
          <button type="button" aria-pressed={tab === "action"} onClick={() => setChosenTab("action")}>
            Perlu tindakan ({needsAction.length})
          </button>
          <button type="button" aria-pressed={tab === "all"} onClick={() => setChosenTab("all")}>
            Semua pesanan ({items.length})
          </button>
        </div>
        <div className="actions">
          <button type="button" onClick={() => void reloadAll()} disabled={loading}>
            {loading ? "Memuat…" : "Muat ulang"}
          </button>
          <button type="button" aria-pressed={calendar} onClick={() => setCalendar((on) => !on)}>
            {calendar ? "Tutup kalender" : "Lihat kalender"}
          </button>
          <button
            type="button"
            aria-expanded={adding}
            aria-controls="tambah-pesanan"
            onClick={() => setAdding((on) => !on)}
          >
            Tambah pesanan
          </button>
        </div>
        <input
          type="search"
          className="search"
          aria-label="Cari ID pesanan, toko, atau produk"
          placeholder="Cari ID / toko"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <label>
          <span className="sr-only">Saring status</span>
          <select value={filter} onChange={(e) => setFilter(e.target.value as Filter)}>
            {FILTERS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <section id="tambah-pesanan" className="card" hidden={!adding} aria-label="Tambah slot dan pesanan">
        <AddOrderForms slots={slots} stores={stores} orders={items} reloadAll={reloadAll} />
      </section>

      <ErrorNotice error={orders.error} onRetry={() => void orders.reload()} />
      <ErrorNotice error={proposals.error} onRetry={() => void proposals.reload()} />
      {!current && <ErrorNotice error={rowAction.error} mutation />}

      {calendar && items.length > 0 && <ArrivalCalendar orders={items} onSelect={setSelected} />}

      {!ready && !orders.error && <p role="status">Memuat pesanan…</p>}
      {ready && (
        <div className="split" data-open={current !== null}>
          <section className="card orders" aria-label="Daftar pesanan">
            <div className="list-head" aria-hidden="true">
              <span>Pesanan</span>
              <span>Tiba</span>
              <span>Batas ubah</span>
              <span>Status</span>
            </div>
            <ul>
              {visible.map((order) => {
                const state = orderState(order, openProposal(order.id));
                return (
                  <li key={order.id}>
                    <button
                      type="button"
                      className="row"
                      aria-current={selected === order.id ? "true" : undefined}
                      onClick={() => setSelected(order.id)}
                      ref={(element) => {
                        if (element) rows.current.set(order.id, element);
                        else rows.current.delete(order.id);
                      }}
                    >
                      <span>
                        <strong>
                          {order.id} · {formatStore(order.store_id)}
                        </strong>
                        <small>
                          {order.qty} {order.unit} · {order.sku}
                        </small>
                      </span>
                      <span>
                        <span className="cell-label">Tiba </span>
                        {formatDate(order.slot.eta_date)}
                      </span>
                      <span>
                        <span className="cell-label">Batas ubah </span>
                        {formatDateTime(order.slot.cutoff_at)}
                      </span>
                      <span>
                        <StatusBadge label={state.label} tone={state.tone} />
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
            {visible.length === 0 && (
              <p className="empty">
                {items.length === 0
                  ? "Belum ada pesanan. Tekan Tambah pesanan untuk membuat slot dan pesanan."
                  : tab === "action" && needsAction.length === 0
                    ? "Tidak ada usulan yang menunggu tindakan Anda. Buka Semua pesanan untuk mencari jadwal aman."
                    : "Tidak ada pesanan yang cocok dengan pencarian atau saringan."}
              </p>
            )}
          </section>
          {current ? (
            <OrderPanel
              key={current.id}
              order={current}
              proposal={openProposal(current.id)}
              otherStoreId={storeIds.find((id) => id !== current.store_id)}
              instruction={instructions[current.id]}
              onInstruction={(value) =>
                setInstructions((all) => {
                  const next = { ...all };
                  if (value === undefined) delete next[current.id];
                  else next[current.id] = value;
                  return next;
                })
              }
              onAnalyze={() => startAnalysis(current)}
              onSaveStatus={(status) => saveStatus(current, status)}
              onClose={() => setSelected(null)}
              action={rowAction}
              headingRef={panelHeading}
            />
          ) : (
            <aside className="card panel">
              <h2>Rincian pesanan</h2>
              <p className="muted">
                Pilih satu pesanan di daftar. Dari sini Anda bisa mencari jadwal aman atau membuka
                usulannya.
              </p>
            </aside>
          )}
        </div>
      )}
    </>
  );
}

export function QueueScreen() {
  return (
    <ProtectedPage title="Antrean pasokan" role="DISTRIBUTOR">
      {() => <Queue />}
    </ProtectedPage>
  );
}
