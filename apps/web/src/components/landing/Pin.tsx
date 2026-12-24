import type { CSSProperties, Ref } from "react";

import styles from "./hero.module.css";
import { NODES, arrival, type Mode, type NodeId } from "./network";

type Props = {
  id: NodeId;
  mode: Mode;
  selected: boolean;
  onSelect: (id: NodeId) => void;
  style?: CSSProperties;
  ref?: Ref<HTMLButtonElement>;
};

/** Label titik pilih di atas poster maupun model 3D. */
export function Pin({ id, mode, selected, onSelect, style, ref }: Props) {
  const days = arrival(id, mode);
  return (
    <button
      ref={ref}
      type="button"
      className={styles.pin}
      data-tone={NODES[id].risk ? "risk" : "safe"}
      aria-pressed={selected}
      style={style}
      onClick={() => onSelect(id)}
    >
      {NODES[id].label}
      {days && (
        <span className={styles.day} data-moved={Boolean(days.was)}>
          {days.was && <s>H{days.was}</s>}H{days.day}
        </span>
      )}
    </button>
  );
}
