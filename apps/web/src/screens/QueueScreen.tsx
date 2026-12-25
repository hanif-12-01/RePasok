"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { ErrorNotice, SuccessNotice, Warning } from "@/components/Notice";
import { ProtectedPage } from "@/components/ProtectedPage";
import { StatusBadge } from "@/components/StatusBadge";
import { apiMutate } from "@/lib/api-client";
import { APP_CONFIG } from "@/lib/config";
import { formatDate, formatDateTime, formatRupiah, formatStore } from "@/lib/format";
import { useAction, useResource } from "@/lib/hooks";
import { lockReason, ORDER_STATUS_LABELS, PROPOSAL_STATE_TEXT } from "@/lib/labels";
import {
  ORDER_STATUSES,
  type ItemList,
  type Order,
  type OrderStatus,
  type ProposalListItem,
  type Slot,
  type SlotListItem,
  type StoreItem,
} from "@/lib/types";

const EMPTY_SLOT = { route_id: "", service: "", eta_date: "", cutoff_at: "", cost_idr: "" };
const EMPTY_ORDER = {
  store_id: "",
  sku: "",
  qty: "",
  unit: "",
  slot_id: "",
  earliest: "",
  latest: "",
};

function unique(values: string[]): string[] {
  return [...new Set(values)];
}

function Suggestions({ id, values }: { id: string; values: string[] }) {
  return (
    <datalist id={id}>
      {values.map((value) => (
        <option key={value} value={value} />
      ))}
    </datalist>
  );
}

function slotOptionLabel(slot: SlotListItem): string {
  const closed = new Date(slot.cutoff_at).getTime() <= Date.now() ? " (batas lewat)" : "";
  return `${formatDate(slot.eta_date)} · ${slot.route_id} / ${slot.service} · ${formatRupiah(
    slot.cost_idr
  )}${closed} · ${slot.id}`;
}

function Queue() {
  const router = useRouter();
  const orders = useResource<ItemList<Order>>("/orders");
  const slots = useResource<ItemList<SlotListItem>>("/slots");
  const stores = useResource<ItemList<StoreItem>>("/stores");
  const proposals = useResource<ItemList<ProposalListItem>>("/proposals");
  const [slotForm, setSlotForm] = useState(EMPTY_SLOT);
  const [orderForm, setOrderForm] = useState(EMPTY_ORDER);
  const [labelDrafts, setLabelDrafts] = useState<Record<string, OrderStatus>>({});
  const [instructions, setInstructions] = useState<Record<string, string>>({});

  async function reloadAll() {
    const results = await Promise.all([orders.reload(),
      slots.reload(),
      stores.reload(),
      proposals.reload(),
    ]);
    return results.every(Boolean);
  }
  const rowAction = useAction(reloadAll);
  const slotAction = useAction(reloadAll);
  const orderAction = useAction(reloadAll);

  const items = orders.data?.items ?? [];
  const slotItems = slots.data?.items ?? [];
  const freeSlots = slotItems.filter((s) => s.order_id === null);
  const storeIds = stores.data?.items.map((s) => s.store_id) ?? [];
  // Pilihan yang sudah tidak tersedia dianggap belum dipilih.
  const chosenSlot = freeSlots.some((s) => s.id === orderForm.slot_id) ? orderForm.slot_id : "";
  const chosenStore = storeIds.includes(orderForm.store_id) ? orderForm.store_id : "";
  const openProposal = (orderId: string) =>
    proposals.data?.items.find(
      ({ state, my_impact }) =>
        (state === "DRAFT" || state === "PENDING" || state === "READY") &&
        "orders" in my_impact &&
        my_impact.orders.some((row) => row.order_id === orderId)
    );
  const loading = orders.loading || slots.loading || stores.loading;

  const setSlotField = (name: keyof typeof EMPTY_SLOT, value: string) =>
    setSlotForm((current) => ({ ...current, [name]: value }));
  const setOrderField = (name: keyof typeof EMPTY_ORDER, value: string) =>
    setOrderForm((current) => ({ ...current, [name]: value }));

  function createSlot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void slotAction
      .run(
        "slot",
        async () => {
          const slot = await apiMutate<Slot>("POST", "/slots", {
            route_id: slotForm.route_id.trim(),
            service: slotForm.service.trim(),
            eta_date: slotForm.eta_date,
            cutoff_at: new Date(slotForm.cutoff_at).toISOString(),
            cost_idr: Number(slotForm.cost_idr),
          });
          await slots.reload();
          setOrderField("slot_id", slot.id);
        },
        "Slot dibuat."
      )
      .then((ok) => {
        if (ok) setSlotForm(EMPTY_SLOT);
      });
  }

  function createOrder(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void orderAction
      .run(
        "order",
        async () => {
          await apiMutate<Order>("POST", "/orders", {
            store_id: chosenStore,
            sku: orderForm.sku.trim(),
            qty: Number(orderForm.qty),
            unit: orderForm.unit.trim(),
            slot_id: chosenSlot,
            earliest: orderForm.earliest,
            latest: orderForm.latest,
          });
          await reloadAll();
        },
        "Pesanan dibuat."
      )
      .then((ok) => {
        if (ok) setOrderForm(EMPTY_ORDER);
      });
  }

  function saveStatus(order: Order, status: OrderStatus) {
    void rowAction
      .run(
        `status:${order.id}`,
        async () => {
          await apiMutate("PATCH", `/orders/${encodeURIComponent(order.id)}`, {
            label_status: status,
            expected_revision: order.revision,
          });
          await orders.reload();
        },
        `Status pesanan ${order.sku} diubah menjadi ${ORDER_STATUS_LABELS[status]}.`
      )
      .then((ok) => {
        if (ok) {
          setLabelDrafts((current) => {
            const next = { ...current };
            delete next[order.id];
            return next;
          });
        }
      });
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
      <section aria-labelledby="judul-antrean">
        <div className="section-head">
          <h2 id="judul-antrean">Daftar pesanan</h2>
          <button
            type="button"
            onClick={() => void reloadAll()}
            disabled={loading}
          >
            {loading ? "Memuat…" : "Muat ulang"}
          </button>
        </div>
        <ErrorNotice error={orders.error} onRetry={() => void orders.reload()} />
        <ErrorNotice error={rowAction.error} mutation />
        <SuccessNotice message={rowAction.notice} />
        {orders.data && items.length === 0 && (
          <p className="card">Belum ada pesanan. Buat slot lalu pesanan di bawah.</p>
        )}
        {!orders.data && orders.loading && <p role="status">Memuat pesanan…</p>}
        <ul className="stack">
          {items.map((order) => {
            const locked = lockReason(order.status);
            const draft = labelDrafts[order.id] ?? order.status;
            const proposal = openProposal(order.id);
            const cutoffPassed = new Date(order.slot.cutoff_at).getTime() <= Date.now();
            return (
              <li key={order.id} className="card">
                <div className="card-head">
                  <h3>
                    {formatStore(order.store_id)} · {order.qty} {order.unit}
                  </h3>
                  <StatusBadge label={ORDER_STATUS_LABELS[order.status] ?? order.status} />
                </div>
                <p className="muted">
                  Pesanan {order.id} · {order.sku}
                </p>
                <dl className="facts">
                  <div>
                    <dt>Tiba</dt>
                    <dd>{formatDate(order.slot.eta_date)}</dd>
                  </div>
                  <div>
                    <dt>Batas perubahan</dt>
                    <dd>{formatDateTime(order.slot.cutoff_at)}</dd>
                  </div>
                  <div>
                    <dt>Kesediaan toko</dt>
                    <dd>{order.opt_in ? "Bersedia ditukar" : "Belum bersedia"}</dd>
                  </div>
                  <div>
                    <dt>Rentang penerimaan</dt>
                    <dd>
                      {formatDate(order.earliest)} – {formatDate(order.latest)}
                    </dd>
                  </div>
                  <div>
                    <dt>Rute / layanan</dt>
                    <dd>
                      {order.slot.route_id} / {order.slot.service}
                    </dd>
                  </div>
                  <div>
                    <dt>Biaya</dt>
                    <dd>{formatRupiah(order.slot.cost_idr)}</dd>
                  </div>
                </dl>
                {locked && <p className="notice">{locked}</p>}
                {!locked && cutoffPassed && (
                  <Warning>Batas waktu perubahan sudah lewat menurut jam perangkat ini.</Warning>
                )}
                {!locked && order.status === "PAID" && (
                  <p className="muted">
                    Pesanan sudah dibayar: kebijakan tukar setelah bayar belum dikonfirmasi.
                  </p>
                )}
                {proposal && (
                  <p className="notice">
                    <strong>{PROPOSAL_STATE_TEXT[proposal.state].label}:</strong> pesanan ini ada di
                    usulan yang masih terbuka.{" "}
                    <Link href={`/usulan/${encodeURIComponent(proposal.proposal_id)}`}>
                      Buka usulan<span className="sr-only"> pesanan {order.id}</span>
                    </Link>
                  </p>
                )}
                {!locked && (
                  <label className="field">
                    <span>
                      Instruksi untuk agen (opsional)
                      <span className="sr-only"> pesanan {order.id}</span>
                    </span>
                    <input
                      maxLength={128}
                      placeholder="Contoh: jangan libatkan Toko B"
                      value={instructions[order.id] ?? ""}
                      onChange={(e) =>
                        setInstructions((current) => ({ ...current, [order.id]: e.target.value }))
                      }
                    />
                  </label>
                )}
                <button
                  type="button"
                  className={proposal ? undefined : "primary"}
                  disabled={locked !== null || rowAction.busy !== null}
                  onClick={() => startAnalysis(order)}
                >
                  {rowAction.busy === `analysis:${order.id}` ? "Mengirim…" : "Cari jadwal aman"}
                  <span className="sr-only"> untuk pesanan {order.id}</span>
                </button>
                <details>
                  <summary>
                    Ubah status label<span className="sr-only"> pesanan {order.id}</span>
                  </summary>
                  {proposal && <p>Mengubah status membatalkan usulan yang masih terbuka.</p>}
                <div className="inline-form">
                  <label className="field">
                    <span>
                      Status label<span className="sr-only"> pesanan {order.id}</span>
                    </span>
                    <select
                      value={draft}
                      onChange={(e) =>
                        setLabelDrafts((current) => ({
                          ...current,
                          [order.id]: e.target.value as OrderStatus,
                        }))
                      }
                    >
                      {ORDER_STATUSES.map((status) => (
                        <option key={status} value={status}>
                          {ORDER_STATUS_LABELS[status]}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button
                    type="button"
                    disabled={draft === order.status || rowAction.busy !== null}
                    onClick={() => saveStatus(order, draft)}
                  >
                    {rowAction.busy === `status:${order.id}` ? "Menyimpan…" : "Simpan status"}
                  </button>
                </div>
                </details>
              </li>
            );
          })}
        </ul>
      </section>

      <details className="card">
        <summary>Tambah slot dan pesanan</summary>
      <form onSubmit={createSlot} aria-labelledby="judul-slot">
        <h2 id="judul-slot">1. Buat slot kirim</h2>
        <ErrorNotice error={slotAction.error} mutation />
        <SuccessNotice message={slotAction.notice} />
        <label className="field">
          <span>Kode rute</span>
          <input
            list="daftar-rute"
            required
            maxLength={64}
            value={slotForm.route_id}
            onChange={(e) => setSlotField("route_id", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Layanan</span>
          <input
            list="daftar-layanan"
            required
            maxLength={64}
            value={slotForm.service}
            onChange={(e) => setSlotField("service", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Tanggal tiba</span>
          <input
            type="date"
            required
            value={slotForm.eta_date}
            onChange={(e) => setSlotField("eta_date", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Batas perubahan (waktu perangkat)</span>
          <input
            type="datetime-local"
            required
            value={slotForm.cutoff_at}
            onChange={(e) => setSlotField("cutoff_at", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Biaya kirim (Rp)</span>
          <input
            type="number"
            inputMode="numeric"
            min={0}
            step={1}
            required
            value={slotForm.cost_idr}
            onChange={(e) => setSlotField("cost_idr", e.target.value)}
          />
        </label>
        <button type="submit" className="primary" disabled={slotAction.busy !== null}>
          {slotAction.busy ? "Menyimpan…" : "Buat slot"}
        </button>
        <Suggestions id="daftar-rute" values={unique(slotItems.map((s) => s.route_id))} />
        <Suggestions id="daftar-layanan" values={unique(slotItems.map((s) => s.service))} />
      </form>

      <form onSubmit={createOrder} aria-labelledby="judul-pesanan-baru">
        <h2 id="judul-pesanan-baru">2. Buat pesanan pada slot</h2>
        <ErrorNotice error={slots.error} onRetry={() => void slots.reload()} />
        <ErrorNotice error={stores.error} onRetry={() => void stores.reload()} />
        <ErrorNotice error={orderAction.error} mutation />
        <SuccessNotice message={orderAction.notice} />
        {slots.data && freeSlots.length === 0 && (
          <p className="notice">Belum ada slot kosong. Buat slot dahulu.</p>
        )}
        {stores.data && storeIds.length === 0 && (
          <Warning>Belum ada toko dalam lingkup distributor ini.</Warning>
        )}
        <label className="field">
          <span>Slot kirim kosong</span>
          <select
            required
            value={chosenSlot}
            onChange={(e) => setOrderField("slot_id", e.target.value)}
          >
            <option value="">Pilih slot</option>
            {freeSlots.map((slot) => (
              <option key={slot.id} value={slot.id}>
                {slotOptionLabel(slot)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Toko</span>
          <select
            required
            value={chosenStore}
            onChange={(e) => setOrderField("store_id", e.target.value)}
          >
            <option value="">Pilih toko</option>
            {storeIds.map((storeId) => (
              <option key={storeId} value={storeId}>
                {formatStore(storeId)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Kode produk (SKU)</span>
          <input
            list="daftar-sku"
            required
            maxLength={64}
            value={orderForm.sku}
            onChange={(e) => setOrderField("sku", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Jumlah</span>
          <input
            type="number"
            inputMode="numeric"
            min={1}
            step={1}
            required
            value={orderForm.qty}
            onChange={(e) => setOrderField("qty", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Satuan</span>
          <input
            list="daftar-satuan"
            required
            maxLength={32}
            value={orderForm.unit}
            onChange={(e) => setOrderField("unit", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Terima paling awal</span>
          <input
            type="date"
            required
            value={orderForm.earliest}
            onChange={(e) => setOrderField("earliest", e.target.value)}
          />
        </label>
        <label className="field">
          <span>Terima paling lambat</span>
          <input
            type="date"
            required
            min={orderForm.earliest || undefined}
            value={orderForm.latest}
            onChange={(e) => setOrderField("latest", e.target.value)}
          />
        </label>
        <button type="submit" className="primary" disabled={orderAction.busy !== null}>
          {orderAction.busy ? "Menyimpan…" : "Buat pesanan"}
        </button>
        <Suggestions id="daftar-sku" values={unique(items.map((o) => o.sku))} />
        <Suggestions id="daftar-satuan" values={unique(items.map((o) => o.unit))} />
      </form>
      </details>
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
