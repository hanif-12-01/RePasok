"use client";

import { useState, type FormEvent } from "react";
import { AppShell } from "@/components/AppShell";
import { ErrorNotice } from "@/components/Notice";
import { apiMutate } from "@/lib/api-client";
import { useAction } from "@/lib/hooks";

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const login = useAction();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void login.run("login", async () => {
      await apiMutate("POST", "/auth/login", { username, password }, { anonymous: true });
      // Beranda memeriksa sesi lalu mengarahkan sesuai peran.
      window.location.assign("/");
    });
  }

  return (
    <AppShell title="Masuk">
      <form className="card" onSubmit={handleSubmit}>
        <ErrorNotice error={login.error} mutation />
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
        <button type="submit" disabled={login.busy !== null}>
          {login.busy ? "Memeriksa…" : "Masuk"}
        </button>
      </form>
    </AppShell>
  );
}
