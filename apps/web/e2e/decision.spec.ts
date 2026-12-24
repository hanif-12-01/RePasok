// Aturan persetujuan demo, diuji sebagai fungsi murni tanpa peramban.
import { expect, test } from "@playwright/test";

import { START, decide, officialDays, proposedDays, type Action, type Decision } from "@/lib/decision";

const ACTIONS: Action[] = [
  { type: "find" },
  { type: "publish" },
  { type: "approve", who: "A" },
  { type: "approve", who: "partner" },
  { type: "reject", who: "A" },
  { type: "reject", who: "partner" },
  { type: "raiseDemand" },
  { type: "replan" },
  { type: "commit" },
  { type: "reset" },
];
const run = (...actions: Action[]) => actions.reduce(decide, START);
const [find, publish, approveA, approvePartner, rejectA, , raise, replan, commit] = ACTIONS;

test("semua keadaan yang bisa dicapai mematuhi aturan persetujuan", () => {
  const seen = new Map<string, Decision>([[JSON.stringify(START), START]]);
  const queue: Decision[] = [START];
  let commits = 0;
  while (queue.length) {
    const from = queue.pop()!;
    for (const action of ACTIONS) {
      const to = decide(from, action);
      if (to.phase === "committed" && from.phase !== "committed") {
        commits++;
        expect(action.type).toBe("commit");
        expect(from).toMatchObject({ phase: "ready", approvedA: true, approvedPartner: true });
      }
      if (to.phase !== "committed") expect(officialDays(to)).toEqual({ A: 6, B: 2, C: 2 });
      if (["start", "draft", "stale", "rejected"].includes(to.phase))
        expect([to.approvedA, to.approvedPartner]).toEqual([false, false]);
      const key = JSON.stringify(to);
      if (!seen.has(key)) {
        seen.set(key, to);
        queue.push(to);
      }
    }
  }
  expect(commits).toBe(2); // hanya A-B dan A-C yang dapat sampai disahkan
});

test("satu persetujuan tidak cukup, dan toko tidak bisa menyetujui dua kali", () => {
  expect(run(find, publish, approveA, commit).phase).toBe("pending");
  expect(run(find, publish, approveA, approveA, commit).phase).toBe("pending");
  expect(run(find, publish, approvePartner, commit).phase).toBe("pending");
  expect(officialDays(run(find, publish, approveA, approvePartner, commit))).toEqual({ A: 2, B: 6, C: 2 });
});

test("kebutuhan naik membatalkan persetujuan; A-C memakai persetujuan baru dan B tetap", () => {
  const stale = run(find, publish, approveA, raise);
  expect(stale).toMatchObject({ phase: "stale", approvedA: false });
  expect(proposedDays(stale)).toBeNull();
  expect(decide(stale, commit)).toBe(stale);
  const draft = decide(stale, replan);
  expect(draft).toMatchObject({ phase: "draft", replanned: true, approvedA: false, approvedPartner: false });
  expect(proposedDays(draft)).toEqual({ A: 2, C: 6 });
  expect(officialDays([publish, approveA, approvePartner, commit].reduce(decide, draft))).toEqual({ A: 2, B: 2, C: 6 });
});

test("menolak menghentikan usulan tanpa mengubah jadwal", () => {
  const rejected = run(find, publish, rejectA);
  expect(rejected.phase).toBe("rejected");
  for (const action of ACTIONS.slice(0, -1)) expect(decide(rejected, action)).toBe(rejected);
});
