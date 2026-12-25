"use client";

import { useState, type FormEvent } from "react";
import { AppShell } from "@/components/AppShell";
import { ErrorNotice } from "@/components/Notice";
import { apiMutate } from "@/lib/api-client";
import { useAction } from "@/lib/hooks";
import { afterLogin } from "@/lib/navigation";
import type { Me } from "@/lib/types";

export function LoginScreen() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const login = useAction();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void login.run("login", async () => {
      const me = await apiMutate<Me>(
        "POST",
        "/auth/login",
        { username, password },
        { anonymous: true }
      );
      const requested = new URLSearchParams(window.location.search).get("lanjut");
      window.location.assign(afterLogin(requested, me.role));
    });
  }

  return (
    <AppShell title="Masuk">
      <div className="login">
        <form className="card" onSubmit={handleSubmit}>
          <ErrorNotice error={login.error} />
          <label className="field">
            <span>Nama pengguna</span>
            <input
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </label>
          <label className="field">
            <span>Kata sandi</span>
            <input
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          <button type="submit" className="primary" disabled={login.busy !== null}>
            {login.busy ? "Memeriksa…" : "Masuk"}
          </button>
        </form>
        <section aria-labelledby="judul-cara">
          <h2 id="judul-cara">Untuk distributor dan toko yang dilayaninya</h2>
          <p>Akun menentukan apa yang terlihat. Setiap toko hanya melihat data tokonya sendiri.</p>
          <ol>
            <li>Distributor mencari jadwal aman bersama agen.</li>
            <li>Kedua toko yang terdampak menyetujui atau menolak.</li>
            <li>Distributor mengesahkan. Baru saat itu jadwal resmi berubah.</li>
          </ol>
        </section>
      </div>
    </AppShell>
  );
}
