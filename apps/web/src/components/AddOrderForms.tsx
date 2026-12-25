"use client";

import { useState, type FormEvent } from "react";
import { ErrorNotice, SuccessNotice, Warning } from "@/components/Notice";
import { apiMutate } from "@/lib/api-client";
import { formatDate, formatRupiah, formatStore } from "@/lib/format";
import { useAction, useResource } from "@/lib/hooks";
import type { ItemList, Order, Slot, SlotListItem, StoreItem } from "@/lib/types";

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

export function AddOrderForms({
  slots,
  stores,
  orders,
  reloadAll,
}: {
  slots: ReturnType<typeof useResource<ItemList<SlotListItem>>>;
  stores: ReturnType<typeof useResource<ItemList<StoreItem>>>;
  orders: Order[];
  reloadAll: () => Promise<boolean>;
}) {
  const [slotForm, setSlotForm] = useState(EMPTY_SLOT);
  const [orderForm, setOrderForm] = useState(EMPTY_ORDER);
  const slotAction = useAction(reloadAll);
  const orderAction = useAction(reloadAll);

  const slotItems = slots.data?.items ?? [];
  const freeSlots = slotItems.filter((s) => s.order_id === null);
  const storeIds = stores.data?.items.map((s) => s.store_id) ?? [];
  // Pilihan yang sudah tidak tersedia dianggap belum dipilih.
  const chosenSlot = freeSlots.some((s) => s.id === orderForm.slot_id) ? orderForm.slot_id : "";
  const chosenStore = storeIds.includes(orderForm.store_id) ? orderForm.store_id : "";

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

  return (
    <>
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
        <Suggestions id="daftar-sku" values={unique(orders.map((o) => o.sku))} />
        <Suggestions id="daftar-satuan" values={unique(orders.map((o) => o.unit))} />
      </form>
    </>
  );
}
