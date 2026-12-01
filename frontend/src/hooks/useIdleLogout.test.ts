import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { APP_ACTIVITY_EVENT, LAST_ACTIVITY_KEY, useIdleLogout } from './useIdleLogout';

const TIMEOUT = 10_000;
const WARN = 3_000;

function setup(active = true) {
  const onTimeout = vi.fn();
  const hook = renderHook(({ on }) => useIdleLogout(on, onTimeout, TIMEOUT, WARN), { initialProps: { on: active } });
  return { onTimeout, hook };
}

describe('useIdleLogout', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it('memberi peringatan hitung mundur lalu logout sekali saat batas tercapai', () => {
    const { onTimeout, hook } = setup();
    act(() => { vi.advanceTimersByTime(TIMEOUT - WARN - 1000); });
    expect(hook.result.current.secondsLeft).toBeNull();
    act(() => { vi.advanceTimersByTime(2000); });
    expect(hook.result.current.secondsLeft).toBeGreaterThan(0);
    expect(hook.result.current.secondsLeft).toBeLessThanOrEqual(WARN / 1000);
    act(() => { vi.advanceTimersByTime(WARN + 2000); });
    expect(onTimeout).toHaveBeenCalledOnce();
    act(() => { vi.advanceTimersByTime(TIMEOUT); });
    expect(onTimeout).toHaveBeenCalledOnce();
  });

  it('interaksi pengguna mengulang hitungan dan menutup peringatan', () => {
    const { onTimeout, hook } = setup();
    act(() => { vi.advanceTimersByTime(TIMEOUT - WARN + 1000); });
    expect(hook.result.current.secondsLeft).not.toBeNull();
    act(() => {
      window.dispatchEvent(new Event('pointerdown'));
      vi.advanceTimersByTime(1000);
    });
    expect(hook.result.current.secondsLeft).toBeNull();
    act(() => { vi.advanceTimersByTime(TIMEOUT - WARN - 2000); });
    expect(onTimeout).not.toHaveBeenCalled();
  });

  it('tombol Tetap masuk mengulang hitungan', () => {
    const { onTimeout, hook } = setup();
    act(() => { vi.advanceTimersByTime(TIMEOUT - 1000); });
    act(() => { hook.result.current.stayActive(); });
    expect(hook.result.current.secondsLeft).toBeNull();
    act(() => { vi.advanceTimersByTime(TIMEOUT - WARN - 1000); });
    expect(onTimeout).not.toHaveBeenCalled();
  });

  it('proses panjang (event app-activity) menjaga pengguna tetap masuk', () => {
    const { onTimeout } = setup();
    for (let i = 0; i < 5; i++) {
      act(() => {
        vi.advanceTimersByTime(TIMEOUT / 2);
        window.dispatchEvent(new Event(APP_ACTIVITY_EVENT));
      });
    }
    expect(onTimeout).not.toHaveBeenCalled();
  });

  it('aktivitas di tab lain (localStorage) ikut dihitung', () => {
    const { onTimeout } = setup();
    for (let i = 0; i < 5; i++) {
      act(() => {
        vi.advanceTimersByTime(TIMEOUT / 2);
        localStorage.setItem(LAST_ACTIVITY_KEY, String(Date.now()));
      });
    }
    expect(onTimeout).not.toHaveBeenCalled();
  });

  it('tidak berjalan saat belum login', () => {
    const { onTimeout, hook } = setup(false);
    act(() => { vi.advanceTimersByTime(TIMEOUT * 3); });
    expect(onTimeout).not.toHaveBeenCalled();
    expect(hook.result.current.secondsLeft).toBeNull();
  });
});
