import type { CSSProperties, Ref } from "react";

import { NODES, type Chip, type NodeId } from "./network";
import styles from "./stage.module.css";

type Props = {
  id: NodeId;
  chip?: Chip;
  selected?: boolean;
  /** Tanpa ini label hanya keterangan, bukan tombol. */
  onSelect?: (id: NodeId) => void;
  style?: CSSProperties;
  ref?: Ref<HTMLElement>;
};

/** Label titik di atas poster maupun model 3D. */
export function Pin({ id, chip, selected, onSelect, style, ref }: Props) {
  const common = { className: styles.pin, "data-tone": NODES[id].risk ? "risk" : "safe", "data-node": id, style };
  const content = (
    <>
      <span>
        {/* di ponsel kata "Toko" hanya untuk pembaca layar: papan nama di gambar sudah menyebutnya */}
        {id !== "warehouse" && <span className={styles.word}>Toko </span>}
        {id === "warehouse" ? NODES[id].label : id}
      </span>
      {chip && (
        <span className={styles.day} data-moved={Boolean(chip.was)}>
          {chip.was && <s>H{chip.was}</s>}H{chip.day}
        </span>
      )}
    </>
  );
  return onSelect ? (
    <button {...common} ref={ref as Ref<HTMLButtonElement>} type="button" aria-pressed={selected} onClick={() => onSelect(id)}>
      {content}
    </button>
  ) : (
    <span {...common} ref={ref}>
      {content}
    </span>
  );
}
