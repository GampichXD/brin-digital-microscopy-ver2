import { useCallback, useEffect, useRef, useState } from 'react';

// Semua peran keluar otomatis setelah tidak ada interaksi selama ini.
export const IDLE_LOGOUT_MS = 30 * 60 * 1000;
// Peringatan (hitung mundur) muncul sejak sisa waktu sebesar ini.
export const IDLE_WARN_MS = 60 * 1000;
// Dibagi antar-tab: aktivitas di satu tab menjaga tab lain tetap masuk.
export const LAST_ACTIVITY_KEY = 'lastActivityAt';
// Proses panjang (auto gather, stitching, rekam video) mengirim event ini supaya pemiliknya
// tidak dikeluarkan di tengah proses walaupun layar tidak disentuh.
export const APP_ACTIVITY_EVENT = 'app-activity';

const INTERACTIONS = ['pointerdown', 'keydown', 'wheel', 'touchstart', 'mousemove', 'scroll'];

function readShared(): number {
  try {
    return Number(localStorage.getItem(LAST_ACTIVITY_KEY)) || 0;
  } catch {
    return 0;
  }
}

/**
 * Hitung waktu tanpa interaksi. Mengembalikan sisa detik selama masa peringatan
 * (null di luar masa itu) dan fungsi untuk tetap masuk. onTimeout dipanggil sekali.
 */
export function useIdleLogout(active: boolean, onTimeout: () => void,
  timeoutMs: number = IDLE_LOGOUT_MS, warnMs: number = IDLE_WARN_MS) {
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const lastRef = useRef(0);
  const lastWriteRef = useRef(0);
  const firedRef = useRef(false);
  const onTimeoutRef = useRef(onTimeout);

  useEffect(() => { onTimeoutRef.current = onTimeout; }, [onTimeout]);

  const markActive = useCallback(() => {
    const now = Date.now();
    lastRef.current = now;
    // Tulis ke localStorage paling sering tiap 5 detik (mousemove sangat sering).
    if (now - lastWriteRef.current > 5000) {
      lastWriteRef.current = now;
      try { localStorage.setItem(LAST_ACTIVITY_KEY, String(now)); } catch { /* ignore */ }
    }
  }, []);

  const stayActive = useCallback(() => {
    lastWriteRef.current = 0;
    markActive();
    setSecondsLeft(null);
  }, [markActive]);

  useEffect(() => {
    if (!active) return;
    firedRef.current = false;
    lastWriteRef.current = 0;
    markActive();

    const check = () => {
      if (firedRef.current) return;
      const last = Math.max(lastRef.current, readShared());
      const idle = Date.now() - last;
      if (idle >= timeoutMs) {
        firedRef.current = true;
        setSecondsLeft(null);
        onTimeoutRef.current();
      } else if (idle >= timeoutMs - warnMs) {
        setSecondsLeft(Math.ceil((timeoutMs - idle) / 1000));
      } else {
        setSecondsLeft((s) => (s === null ? s : null));
      }
    };

    INTERACTIONS.forEach((e) => window.addEventListener(e, markActive, { passive: true }));
    window.addEventListener(APP_ACTIVITY_EVENT, markActive);
    // Layar HP menyala lagi setelah lama mati: langsung periksa, jangan tunggu interval.
    document.addEventListener('visibilitychange', check);
    const timer = window.setInterval(check, 1000);
    return () => {
      INTERACTIONS.forEach((e) => window.removeEventListener(e, markActive));
      window.removeEventListener(APP_ACTIVITY_EVENT, markActive);
      document.removeEventListener('visibilitychange', check);
      window.clearInterval(timer);
      setSecondsLeft(null);
    };
  }, [active, timeoutMs, warnMs, markActive]);

  return { secondsLeft, stayActive };
}
