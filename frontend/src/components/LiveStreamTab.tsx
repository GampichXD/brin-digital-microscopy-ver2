import { useState, useEffect, useRef } from 'react';
import { Settings, Square, Video, Crosshair, CameraOff, Maximize, Save, Activity, Thermometer, ArrowUp, ArrowDown, ArrowLeft, ArrowRight, Move, Gamepad2, MousePointerSquareDashed, RotateCcw, Aperture, AlertOctagon, Folder, ChevronDown, Camera, Ban } from 'lucide-react';
import api from '../utils/api';
import { APP_ACTIVITY_EVENT } from '../hooks/useIdleLogout';
import type { KeypadConfig } from '../App';
import { useTranslation } from '../hooks/useTranslation';
import { useGlobalContext } from '../context/GlobalContext';
import { showToast } from '../utils/toast';

const StreamCanvas = ({ videoSrc, themeClasses, cameraStatus }: { videoSrc: string | null, themeClasses: any, cameraStatus?: string | null }) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!videoSrc || !canvasRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const img = new Image();
    img.onload = () => {
      // Set canvas internal resolution only once or if it doesn't match the image's aspect ratio
      // It's better to just set it to the native image resolution and let CSS handle the scaling
      if (canvas.width !== img.width || canvas.height !== img.height) {
        canvas.width = img.width;
        canvas.height = img.height;
      }

      // Draw image directly. Since the canvas matches the image resolution exactly, 
      // we don't need complex centerShift calculations. CSS object-cover will handle the display.
      ctx.drawImage(img, 0, 0, img.width, img.height);
    };
    img.src = videoSrc;
  }, [videoSrc]);

  if (!videoSrc && cameraStatus === 'OFFLINE') {
    return (
      <p className={`text-sm font-bold text-center px-4 ${themeClasses.textMuted}`}>
        Kamera Jetson tidak merespons. Matikan lalu nyalakan lagi tombol kamera untuk mencoba membukanya.
      </p>
    );
  }

  if (!videoSrc) {
    return (
      <div className="flex flex-col items-center">
        <div className="w-10 h-10 border-4 border-blue-500 border-t-transparent rounded-full animate-spin mb-3"></div>
        <p className={`text-sm font-bold text-center px-4 ${themeClasses.textMuted}`}>Menghubungkan Aliran Citra Global...</p>
      </div>
    );
  }

  // Use object-cover in CSS to handle aspect ratio scaling
  return <canvas ref={canvasRef} className="w-full h-full object-cover rounded-2xl" />;
};

interface LiveStreamTabProps {
  openKeypad: (config: KeypadConfig) => void;
  cameraActive: boolean;
  setCameraActive: (val: boolean) => void;
  videoSrc: string | null;
  frameCounterRef: { current: number };
  cameraStatus?: string | null;
  grblStatus: string;
  setGrblStatus: (val: string) => void;
  lastEchoGCode: string;
  setLastEchoGCode: (val: string) => void;
  jetsonTemperatures: { cpu: number | null, gpu: number | null };
  limitSwitchState: string;
  wsRef: React.MutableRefObject<WebSocket | null>;
  availableFolders: { id: string, name: string }[];
  onRefreshFolders: () => void;
  streamRole?: 'PILOT' | 'SPECTATOR' | 'QUEUED' | 'DISCONNECTED';
  currentUserRole?: string;
  roomState?: any;
}

export default function LiveStreamTab({
  openKeypad,
  cameraActive,
  setCameraActive,
  videoSrc,
  frameCounterRef,
  cameraStatus,
  grblStatus,
  setGrblStatus,
  lastEchoGCode,
  setLastEchoGCode,
  jetsonTemperatures,
  limitSwitchState,
  wsRef,
  availableFolders,
  onRefreshFolders,
  streamRole = 'DISCONNECTED',
  currentUserRole = 'OPERATOR',
  roomState = null
}: LiveStreamTabProps) {
  const { isDarkMode, globalVirtualKeyboard, isSystemHardwareEnabled } = useGlobalContext();
  const { t } = useTranslation();

  const [controlMode, setControlMode] = useState<'dpad' | 'joystick'>('dpad');
  const joystickVectorRef = useRef({ x: 0, y: 0 });
  const joystickActiveRef = useRef(false);

  const [xyStepUnit, setXyStepUnit] = useState<'mm' | 'inch'>('mm');
  const [xyStepValue, setXyStepValue] = useState<string>("1");
  const [zStepValue, setZStepValue] = useState<string>("1");

  const [targetX, setTargetX] = useState<string>("0");
  const [targetY, setTargetY] = useState<string>("0");
  const [targetZ, setTargetZ] = useState<string>("0");

  const [feedRate, setFeedRate] = useState<string>("250");
  const [backlash, setBacklash] = useState<string>("0.05");
  const [acceleration, setAcceleration] = useState<string>("10");
  const [settleTime, setSettleTime] = useState<string>("500");

  const [shutterSpeed, setShutterSpeed] = useState<string>("15000");
  const [iso, setIso] = useState<string>("200");
  // Nilai yang benar-benar aktif di kamera, dilaporkan Jetson lewat telemetri.
  const [activeCam, setActiveCam] = useState<{ shutter_us: number | null; iso: number | null } | null>(null);
  const [targetFps, setTargetFps] = useState<string>("30");

  // ── Soft Limit Switch ──
  const [softLimitEnabled, setSoftLimitEnabled] = useState(false);
  const [softLimit, setSoftLimit] = useState({ xMin: '', xMax: '', yMin: '', yMax: '', zMin: '', zMax: '' });
  const [atLimit, setAtLimit] = useState<Record<string, boolean>>({});
  const num = (s: string): number | null => (s === '' || s == null || isNaN(parseFloat(s)) ? null : parseFloat(s));

  const [showFps, setShowFps] = useState(true);
  const [showCoordinates, setShowCoordinates] = useState(true);
  const [showFpsGraph, setShowFpsGraph] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  // Rekaman panjang tanpa sentuhan tidak boleh memicu logout otomatis.
  useEffect(() => {
    if (!isRecording) return;
    const t = window.setInterval(() => window.dispatchEvent(new Event(APP_ACTIVITY_EVENT)), 30000);
    return () => window.clearInterval(t);
  }, [isRecording]);
  const [recordingTime, setRecordingTime] = useState(0);
  const videoCountRef = useRef<number>(0);
  const activeRecordFolderIdRef = useRef<string>('');
  const checkVideoIntervalRef = useRef<any>(null);

  const [selectedFolderId, setSelectedFolderId] = useState<string>('');

  const videoContainerRef = useRef<HTMLDivElement>(null);

  // State koordinat lokal untuk keperluan interpolasi transisi D-Pad
  const [motorPos, setMotorPos] = useState({ x: 0.00, y: 0.00, z: 0 });
  const [joystickVector, setJoystickVector] = useState({ x: 0, y: 0 });

  // Real-time FPS Calculation
  const [actualFps, setActualFps] = useState<number>(0);
  const [fpsHistory, setFpsHistory] = useState<number[]>(Array(20).fill(0));

  useEffect(() => {
    let interval: any;
    if (cameraActive) {
      interval = setInterval(() => {
        const fps = frameCounterRef.current;
        frameCounterRef.current = 0;
        setActualFps(fps);
        setFpsHistory(prev => [...prev.slice(1), fps]);
      }, 1000);
    } else {
      frameCounterRef.current = 0;
      setActualFps(0);
      setFpsHistory(Array(20).fill(0));
    }
    return () => clearInterval(interval);
  }, [cameraActive, frameCounterRef]);

  // Muat konfigurasi soft limit + CNC/kamera dari server saat mount
  useEffect(() => {
    api.get<Record<string, string>>('/api/hardware/config').then(({ data }) => {
      if (data.softLimitsEnabled != null) setSoftLimitEnabled(data.softLimitsEnabled === '1');
      setSoftLimit(prev => ({
        xMin: data.softLimit_x_min ?? prev.xMin, xMax: data.softLimit_x_max ?? prev.xMax,
        yMin: data.softLimit_y_min ?? prev.yMin, yMax: data.softLimit_y_max ?? prev.yMax,
        zMin: data.softLimit_z_min ?? prev.zMin, zMax: data.softLimit_z_max ?? prev.zMax,
      }));
      if (data.feedRate) setFeedRate(data.feedRate);
      if (data.backlash) setBacklash(data.backlash);
      if (data.acceleration) setAcceleration(data.acceleration);
      if (data.settle_time) setSettleTime(data.settle_time);
      if (data.shutter_speed) setShutterSpeed(data.shutter_speed);
      if (data.exposure) setIso(data.exposure);  // backend menyimpan ISO dengan kunci "exposure"
    }).catch(() => {});
  }, []);

  // Dengar TELEMETRY_DATA dari WS untuk status "sedang menyentuh batas"
  useEffect(() => {
    const ws = wsRef.current;
    if (!ws) return;
    const onMsg = (ev: MessageEvent) => {
      // Frame video berukuran puluhan KB; jangan di-parse ulang di sini.
      if (typeof ev.data !== 'string' || ev.data.length > 20000) return;
      try {
        const m = JSON.parse(ev.data);
        if (m.event !== 'TELEMETRY_DATA') return;
        if (m.at_limit) {
          // Hindari render ulang tab 5 kali per detik kalau statusnya tidak berubah.
          setAtLimit(prev => (JSON.stringify(prev) === JSON.stringify(m.at_limit) ? prev : m.at_limit));
        }
        if (m.camera_settings) {
          setActiveCam(prev => (prev && prev.shutter_us === m.camera_settings.shutter_us && prev.iso === m.camera_settings.iso) ? prev : m.camera_settings);
        }
      } catch { /* ignore */ }
    };
    ws.addEventListener('message', onMsg);
    return () => ws.removeEventListener('message', onMsg);
  }, [wsRef, wsRef.current]);

  const applySoftLimits = async (enabled: boolean, sl = softLimit) => {
    try {
      await api.post('/api/hardware/cnc/soft-limits', {
        enabled,
        x_min: num(sl.xMin), x_max: num(sl.xMax),
        y_min: num(sl.yMin), y_max: num(sl.yMax),
        z_min: num(sl.zMin), z_max: num(sl.zMax),
      });
      showToast('Soft limit diterapkan ke Jetson.', 'success');
    } catch {
      showToast('Gagal menerapkan soft limit.', 'error');
    }
  };

  // Pre-check di frontend: potong / blokir sebelum kirim ke motor.
  // return: {value, blocked}  (value = nilai gerak yang sudah dipotong)
  const clampToLimit = (axis: 'X' | 'Y' | 'Z', current: number, target: number) => {
    if (!softLimitEnabled) return { value: target, hit: 0 as -1 | 0 | 1 };
    const lo = num(axis === 'X' ? softLimit.xMin : axis === 'Y' ? softLimit.yMin : softLimit.zMin);
    const hi = num(axis === 'X' ? softLimit.xMax : axis === 'Y' ? softLimit.yMax : softLimit.zMax);
    if (lo != null && target < lo) return { value: lo, hit: -1 as const };
    if (hi != null && target > hi) return { value: hi, hit: 1 as const };
    void current;
    return { value: target, hit: 0 as const };
  };

  const generateFpsSvgPoints = () => {
    return fpsHistory.map((fps, i) => {
      const x = (i * (100 / 19)).toFixed(1);
      // Map FPS 0-60 to Y 40-0
      const y = (40 - (Math.min(fps, 60) / 60) * 40).toFixed(1);
      return `${x},${y}`;
    }).join(' ');
  };

  const themeClasses = {
    panel: isDarkMode ? 'bg-gray-900 border-gray-700' : 'bg-white border-gray-200',
    text: isDarkMode ? 'text-gray-100' : 'text-gray-900',
    textMuted: isDarkMode ? 'text-gray-400' : 'text-gray-500',
    btnTouch: isDarkMode ? 'bg-gray-800 border-gray-600 hover:bg-gray-700 active:bg-gray-600' : 'bg-gray-100 border-gray-300 hover:bg-gray-200 active:bg-gray-300',
    input: isDarkMode ? 'bg-gray-950 border-gray-700 text-blue-400' : 'bg-white border-gray-300 text-blue-600',
  };



  useEffect(() => {
    if (lastEchoGCode && lastEchoGCode.startsWith("X:")) {
      const timer = setTimeout(() => {
        try {
          const parts = lastEchoGCode.split(" ");
          setTargetX(parts[0].replace("X:", ""));
          setTargetY(parts[1].replace("Y:", ""));
          setTargetZ(parts[2].replace("Z:", ""));

          setMotorPos({
            x: parseFloat(parts[0].replace("X:", "")),
            y: parseFloat(parts[1].replace("Y:", "")),
            z: parseFloat(parts[2].replace("Z:", ""))
          });
        } catch (e) {
          console.error("Gagal mem-parsing koordinat motor dari lastEchoGCode:", e);
        }
      }, 0);

      return () => {
        clearTimeout(timer);
      };
    }
  }, [lastEchoGCode]);

  useEffect(() => {
    let interval: any;
    if (isRecording) {
      interval = setInterval(() => {
        setRecordingTime(prev => prev + 1);
      }, 1000);
    } else {
      setRecordingTime(0);
    }
    return () => clearInterval(interval);
  }, [isRecording]);

  // Removed interval cleanup on unmount to allow background polling to finish globally

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      videoContainerRef.current?.requestFullscreen().catch(err => {
        console.error("Error attempting to enable fullscreen:", err);
      });
    } else {
      document.exitFullscreen();
    }
  };

  const triggerKeypad = (title: string, currentValue: string, setter: (val: string) => void) => {
    if (!globalVirtualKeyboard) return;
    openKeypad({
      visible: true,
      title: title,
      value: currentValue,
      onUpdate: setter
    });
  };

  const toMm = (axis: 'X' | 'Y' | 'Z') => {
    const rawValue = axis === 'Z' ? parseFloat(zStepValue) : parseFloat(xyStepValue);
    const safeValue = Number.isFinite(rawValue) ? rawValue : 0;
    return axis === 'Z' ? safeValue : safeValue * (xyStepUnit === 'inch' ? 25.4 : 1);
  };

  const sendCncSettings = async () => {
    try {
      await api.post('/api/hardware/cnc/settings', {
        feed_rate: parseFloat(feedRate),
        backlash: parseFloat(backlash),
        acceleration: parseFloat(acceleration),
        settle_time: parseInt(settleTime, 10),
      });
      showToast('Parameter CNC berhasil diterapkan ke controller.', 'success');
    } catch (error) {
      console.error('Gagal menerapkan parameter CNC:', error);
      showToast(errorDetail(error, 'Gagal menerapkan parameter CNC'), 'error');
    }
  };

  const sendMotorCommand = async (axis: 'X' | 'Y' | 'Z', direction: '+' | '-') => {
    if (!isSystemHardwareEnabled) return;

    // Kompensasi backlash hanya di Jetson (jog_relative), yang tahu arah gerak terakhir.
    const stepMm = toMm(axis);
    let adjustedValue = direction === '+' ? stepMm : -stepMm;

    // ── SOFT LIMIT (pre-check) ──
    const curAxis = motorPos[axis.toLowerCase() as 'x' | 'y' | 'z'];
    const { value: clampedTarget, hit } = clampToLimit(axis, curAxis, curAxis + adjustedValue);
    if (hit !== 0) {
      adjustedValue = parseFloat((clampedTarget - curAxis).toFixed(3));
      if (Math.abs(adjustedValue) < 1e-3) {
        showToast(`Batas ${hit < 0 ? '-' : '+'}${axis} tercapai — motor tidak digerakkan.`, 'error');
        return;
      }
      showToast(`Gerak dipotong: berhenti di batas ${hit < 0 ? '-' : '+'}${axis} (${clampedTarget}).`, 'info');
    }

    const gcodeStr = axis === 'Z'
      ? `G1 Z${adjustedValue.toFixed(3)} F200`
      : `G1 ${axis}${adjustedValue.toFixed(3)} F${feedRate}`;

    setMotorPos(prev => ({
      ...prev,
      [axis.toLowerCase()]: parseFloat((prev[axis.toLowerCase() as keyof typeof prev] + adjustedValue).toFixed(2))
    }));

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      setGrblStatus('MOVING...');
      setLastEchoGCode(gcodeStr);
      wsRef.current.send(JSON.stringify({
        action: 'MOVE_MOTOR',
        gcode: gcodeStr
      }));
    } else {
      await api.post('/api/hardware/motor/move', {
        axis,
        value: adjustedValue,
        feed_rate: parseFloat(feedRate),
        unit: axis === 'Z' ? 'step' : xyStepUnit
      }).catch(err => console.error(err));
    }

    const settleMs = Math.max(0, parseInt(settleTime, 10) || 0);
    if (settleMs > 0) {
      await new Promise(resolve => setTimeout(resolve, settleMs));
    }
  };

  const CNC_DEFAULT = { feed: 250, backlash: 0.05, acceleration: 10, settle: 500 };

  const errorDetail = (error: any, fallback: string) => {
    const status = error?.response?.status;
    const detail = error?.response?.data?.detail;
    if (status === 409 && typeof detail === 'string') return `${fallback}: ${detail}. Ambil alih kendali (Pilot) dulu.`;
    if (status === 403) return `${fallback}: khusus Admin.`;
    if (status === 503) return `${fallback}: hardware bus sedang nonaktif.`;
    if (typeof detail === 'string') return `${fallback}: ${detail}`;
    return fallback;
  };

  const applyCamera = async (shutterRaw: number, isoRaw: number) => {
    if (!Number.isFinite(shutterRaw) || !Number.isFinite(isoRaw)) {
      showToast('Isi shutter dan ISO dengan angka.', 'warning');
      return;
    }
    const shutter = Math.round(shutterRaw);
    const isoVal = Math.round(isoRaw);
    setShutterSpeed(String(shutter));
    setIso(String(isoVal));
    try {
      await api.post('/api/hardware/camera/settings', { shutter_speed: shutter, iso: isoVal });
      showToast('Pengaturan kamera dikirim. Gambar akan berhenti sebentar (±5 detik) selama kamera dimulai ulang.', 'success');
    } catch (error) {
      console.error('Gagal menerapkan konfigurasi kamera:', error);
      showToast(errorDetail(error, 'Gagal menerapkan pengaturan kamera'), 'error');
    }
  };

  const handleApplyCameraSettings = () => applyCamera(parseFloat(shutterSpeed), parseFloat(iso));

  // Khusus Admin: kembali ke eksposur otomatis, keadaan kamera saat main.py baru dinyalakan.
  const handleDefaultCamera = async () => {
    try {
      await api.post('/api/hardware/config/camera/default');
      showToast('Kamera dikembalikan ke eksposur otomatis. Gambar berhenti sebentar (±5 detik).', 'success');
    } catch (error) {
      showToast(errorDetail(error, 'Gagal mengembalikan kamera'), 'error');
    }
  };

  const handleDefaultParams = async () => {
    setFeedRate(String(CNC_DEFAULT.feed));
    setBacklash(String(CNC_DEFAULT.backlash));
    setAcceleration(String(CNC_DEFAULT.acceleration));
    setSettleTime(String(CNC_DEFAULT.settle));
    try {
      await api.post('/api/hardware/cnc/settings', {
        feed_rate: CNC_DEFAULT.feed, backlash: CNC_DEFAULT.backlash,
        acceleration: CNC_DEFAULT.acceleration, settle_time: CNC_DEFAULT.settle,
      });
      showToast('Parameter CNC dikembalikan ke bawaan.', 'success');
    } catch (error) {
      showToast(errorDetail(error, 'Gagal mengembalikan parameter CNC'), 'error');
    }
  };


  const handleGoToCoordinates = async () => {
    if (!isSystemHardwareEnabled || isControlsDisabled) return;

    const x = parseFloat(targetX);
    const y = parseFloat(targetY);
    const z = parseFloat(targetZ);

    if (isNaN(x) || isNaN(y) || isNaN(z)) {
      showToast('Koordinat tidak valid', 'error');
      return;
    }

    // ── SOFT LIMIT (pre-check) — potong target ke dalam batas ──
    const cx = clampToLimit('X', motorPos.x, x);
    const cy = clampToLimit('Y', motorPos.y, y);
    const cz = clampToLimit('Z', motorPos.z, z);
    if (cx.hit || cy.hit || cz.hit) {
      showToast('Target di luar soft limit — dipotong ke batas.', 'info');
    }
    const tx = cx.value, ty = cy.value, tz = cz.value;

    const gcodeStr = `G0 X${tx.toFixed(3)} Y${ty.toFixed(3)} Z${tz.toFixed(3)}`;

    setMotorPos({ x: tx, y: ty, z: tz });

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      setGrblStatus('MOVING...');
      setLastEchoGCode(gcodeStr);
      wsRef.current.send(JSON.stringify({
        action: 'MOVE_MOTOR',
        gcode: gcodeStr
      }));
    } else {
      // API fallback not implemented yet for absolute positioning in motor driver, but WS is standard
      showToast('Koneksi WebSocket terputus', 'error');
    }
  };

  const handleTakeover = () => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'TAKEOVER' }));
    }
  };

  const isLockedOut = streamRole === 'QUEUED';
  const isSpectator = streamRole === 'SPECTATOR';
  const isControlsDisabled = isLockedOut || isSpectator || streamRole === 'DISCONNECTED' || !isSystemHardwareEnabled;

  return (
    <div className={`h-full flex flex-col lg:flex-row gap-3 lg:gap-4 ${isLockedOut ? 'opacity-80' : ''}`}>

      {/* KIRI: VIDEO & HUD LAYER */}
      <div ref={videoContainerRef} data-tour="live-video" className={`sticky top-0 z-40 lg:relative lg:z-auto w-full lg:w-3/5 h-[300px] sm:h-[450px] lg:h-full rounded-2xl border-2 flex flex-col items-center justify-center shrink-0 overflow-hidden ${cameraActive && !isLockedOut ? 'border-green-500/50 bg-black' : 'border-dashed ' + themeClasses.panel}`}>
        {isLockedOut ? (
          <div className="flex flex-col items-center text-center p-6 bg-slate-900/90 w-full h-full justify-center text-slate-200">
            <AlertOctagon className="w-16 h-16 text-yellow-500 mb-4 animate-pulse" />
            <h3 className="text-xl font-bold mb-2 text-white">Batas Penonton Penuh (3/3)</h3>
            <p className="max-w-md">Anda berada dalam antrean. Menunggu giliran untuk mendapatkan saluran transmisi video.</p>
          </div>
        ) : cameraActive ? (
          <StreamCanvas videoSrc={videoSrc} themeClasses={themeClasses} cameraStatus={cameraStatus} />
        ) : (
          <div className="flex flex-col items-center">
            <CameraOff size={64} className={`mb-4 ${themeClasses.textMuted}`} />
            <p className={`text-xl font-bold ${themeClasses.textMuted}`}>Kamera Mati</p>
          </div>
        )}

        {/* TOP LEFT HUD: COORDINATES */}
        {cameraActive && showCoordinates && (
          <div className="absolute top-2 left-2 sm:top-4 sm:left-4 bg-black/60 backdrop-blur-md border border-white/10 rounded-xl px-2 py-1.5 sm:p-3 text-white shadow-lg pointer-events-none z-10 flex gap-2 sm:gap-4 max-w-[calc(100%-4.5rem)] sm:max-w-none">
            <div className="flex flex-col items-center">
              <span className="text-[9px] sm:text-[10px] text-red-400 font-bold mb-0.5 tracking-wider">X (mm)</span>
              <span className="font-mono font-bold text-xs sm:text-sm tabular-nums">{motorPos.x.toFixed(2)}</span>
            </div>
            <div className="w-px bg-white/20"></div>
            <div className="flex flex-col items-center">
              <span className="text-[9px] sm:text-[10px] text-green-400 font-bold mb-0.5 tracking-wider">Y (mm)</span>
              <span className="font-mono font-bold text-xs sm:text-sm tabular-nums">{motorPos.y.toFixed(2)}</span>
            </div>
            <div className="w-px bg-white/20"></div>
            <div className="flex flex-col items-center">
              <span className="text-[9px] sm:text-[10px] text-blue-400 font-bold mb-0.5 tracking-wider">Z (stp)</span>
              <span className="font-mono font-bold text-xs sm:text-sm tabular-nums">{motorPos.z}</span>
            </div>
          </div>
        )}

        {/* TOP RIGHT HUD: TOGGLES & FPS */}
        <div className="absolute top-2 right-2 sm:top-4 sm:right-4 flex flex-col items-end gap-2 z-10">
          {cameraActive && (
            <>
              <div className="flex flex-col sm:flex-row gap-1 sm:gap-2 bg-black/60 backdrop-blur-md border border-white/10 rounded-xl p-1 shadow-lg pointer-events-auto">
                <button aria-label="Toggle Coordinates" onClick={() => setShowCoordinates(!showCoordinates)} className={`p-2 rounded-lg transition-colors ${showCoordinates ? 'bg-blue-500 text-white' : 'text-gray-400 hover:text-white'}`} title="Toggle Coordinates">
                  <Crosshair size={18} />
                </button>
                <button aria-label="Toggle FPS" onClick={() => setShowFps(!showFps)} className={`p-2 rounded-lg transition-colors ${showFps ? 'bg-blue-500 text-white' : 'text-gray-400 hover:text-white'}`} title="Toggle FPS">
                  <Activity size={18} />
                </button>
                <button aria-label="Fullscreen" onClick={toggleFullscreen} className="p-2 rounded-lg text-gray-400 hover:text-white transition-colors" title="Fullscreen">
                  <Maximize size={18} />
                </button>
              </div>
              {showFps && (
                <div className="bg-black/60 backdrop-blur-md border border-white/10 rounded-xl px-2 py-1 sm:px-3 sm:py-1.5 text-white font-mono font-bold text-xs sm:text-sm shadow-lg pointer-events-none">
                  FPS: {actualFps} <span className="hidden sm:inline text-xs font-normal text-gray-400">({targetFps} target)</span>
                </div>
              )}
            </>
          )}
        </div>

        {/* BOTTOM LEFT HUD: RECORDING */}
        {cameraActive && (
          <div className="absolute bottom-3 left-3 sm:bottom-6 sm:left-6 z-10 flex gap-2 sm:gap-3">
            {!isRecording ? (
              <>
                {/* FOLDER SELECTION ICON -> EXPANDS TO DROPDOWN */}
                <label className="relative flex items-center justify-start h-12 w-12 hover:w-[220px] focus-within:w-[220px] px-3 bg-black/60 hover:bg-gray-900/80 focus-within:bg-gray-900/80 backdrop-blur-md border border-white/10 rounded-full shadow-2xl transition-all duration-300 overflow-hidden group cursor-pointer outline-none">
                  <Folder size={24} className="shrink-0 text-gray-300 group-hover:text-blue-400 group-focus-within:text-blue-400 transition-colors pointer-events-none" />
                  <div className="opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 ml-3 overflow-hidden transition-opacity duration-300 flex items-center w-full">
                    <select aria-label="Folder tujuan rekaman"
                      value={selectedFolderId}
                      onChange={(e) => setSelectedFolderId(e.target.value)}
                      className="bg-transparent text-sm text-white font-bold outline-none appearance-none pr-6 cursor-pointer w-[150px] text-ellipsis overflow-hidden whitespace-nowrap"
                    >
                      <option value="" className={isDarkMode ? 'bg-gray-800 text-white' : 'bg-white text-gray-900'}>{t('autoCreate')}</option>
                      {availableFolders.map(f => (
                        <option key={f.id} value={f.id} className={isDarkMode ? 'bg-gray-800 text-white' : 'bg-white text-gray-900'}>{f.name}</option>
                      ))}
                    </select>
                    <ChevronDown size={14} className="text-gray-400 absolute right-3 pointer-events-none top-1/2 -translate-y-1/2" />
                  </div>
                </label>

                {/* RECORD VIDEO ICON -> EXPANDS TO TEXT */}
                <button onClick={async () => {
                  let folderIdToUse = selectedFolderId;
                  if (!folderIdToUse) {
                    try {
                      const now = new Date();
                      const pad = (n: number) => n.toString().padStart(2, '0');
                      const folderName = `Live Video ${pad(now.getDate())}-${pad(now.getMonth() + 1)}-${now.getFullYear()} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
                      const currentUser = localStorage.getItem('username') || "Unknown User";
                      const res = await api.post('/api/dataset/folders', {
                        name: folderName,
                        object_type: "Video",
                        date: now.toISOString().split('T')[0],
                        operator: currentUser
                      });
                      folderIdToUse = res.data.id;
                      setSelectedFolderId(folderIdToUse);
                      onRefreshFolders();
                    } catch (e) {
                      showToast("Gagal membuat folder otomatis", 'error');
                      return;
                    }
                  }
                  activeRecordFolderIdRef.current = folderIdToUse;

                  setIsRecording(true);
                  if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                    wsRef.current.send(JSON.stringify({ action: "START_RECORDING", folder_id: folderIdToUse }));
                    const folder = availableFolders.find(f => f.id === folderIdToUse);
                    videoCountRef.current = folder ? (folder as any).video_count || 0 : 0;
                  }
                }} className="flex items-center justify-start h-12 w-12 hover:w-[170px] focus:w-[170px] active:w-[170px] px-3 bg-red-600 hover:bg-red-700 focus:bg-red-700 active:bg-red-700 text-white rounded-full shadow-2xl transition-all duration-300 overflow-hidden group outline-none">
                  <Video size={24} className="shrink-0 pointer-events-none" />
                  <span className="opacity-0 group-hover:opacity-100 group-focus:opacity-100 group-active:opacity-100 ml-3 overflow-hidden whitespace-nowrap transition-opacity duration-300 font-bold">
                    Record Video
                  </span>
                </button>
              </>
            ) : (
              <div className="flex gap-3 bg-red-600/90 backdrop-blur-md rounded-xl p-2 shadow-lg items-center animate-pulse-slow">
                <div className="px-3 py-1 flex items-center font-mono font-bold text-white tracking-widest border-r border-white/20">
                  <div className="w-2 h-2 rounded-full bg-white animate-ping mr-3"></div>
                  {Math.floor(recordingTime / 60).toString().padStart(2, '0')}:{(recordingTime % 60).toString().padStart(2, '0')}
                </div>
                <button onClick={() => {
                  setIsRecording(false);
                  if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                    wsRef.current.send(JSON.stringify({ action: "STOP_RECORDING" }));
                  }
                  showToast("Menyimpan video... Estimasi upload: ~15 detik.", 'info');

                  // Polling backend untuk memeriksa apakah video_count bertambah (upload selesai)
                  if (checkVideoIntervalRef.current) clearInterval(checkVideoIntervalRef.current);
                  let attempts = 0;
                  const targetFolder = activeRecordFolderIdRef.current;
                  checkVideoIntervalRef.current = setInterval(async () => {
                    attempts++;
                    // 60 attempts * 1000ms = 60s timeout
                    if (attempts > 60) {
                      if (checkVideoIntervalRef.current) clearInterval(checkVideoIntervalRef.current);
                      showToast("Waktu sinkronisasi video habis. Periksa koneksi VPS.", 'error');
                      return;
                    }
                    try {
                      const res = await api.get('/api/dataset/folders');
                      const updatedFolder = res.data.find((f: any) => f.id === targetFolder);
                      if (updatedFolder && (updatedFolder.video_count || 0) > videoCountRef.current) {
                        showToast("Video berhasil diunggah ke Database!", 'success');
                        onRefreshFolders();
                        if (checkVideoIntervalRef.current) clearInterval(checkVideoIntervalRef.current);
                      }
                    } catch (e) { }
                  }, 1000);
                }} className="h-10 w-[50px] hover:w-[110px] focus:w-[110px] active:w-[110px] px-[17px] bg-white text-red-600 hover:bg-gray-100 focus:bg-gray-100 active:bg-gray-100 font-bold rounded-full flex items-center justify-start shadow-[0_0_15px_rgba(255,255,255,0.3)] transition-all duration-300 overflow-hidden group outline-none">
                  <Square size={16} fill="currentColor" className="shrink-0 transition-all pointer-events-none" />
                  <span className="opacity-0 group-hover:opacity-100 group-focus:opacity-100 group-active:opacity-100 ml-2 whitespace-nowrap transition-opacity duration-300">STOP</span>
                </button>
                <div className="flex flex-col ml-2">
                  <span className="text-[10px] text-red-200 font-bold uppercase tracking-wider">REC</span>
                  <span className="font-mono font-bold text-sm text-white animate-pulse">
                    LIVE
                  </span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* BOTTOM RIGHT: CAMERA ON/OFF */}
        <button
          disabled={!isSystemHardwareEnabled}
          onClick={() => {
            const nextState = !cameraActive;
            setCameraActive(nextState);
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify({ action: nextState ? 'START_STREAM' : 'STOP_STREAM' }));
            }
            showToast(
              nextState ? 'Sensor Optik IMX477 Berhasil Diaktifkan!' : 'Stream Kamera Dinonaktifkan.',
              nextState ? 'success' : 'info'
            );
          }}
          className={`absolute bottom-3 right-3 sm:bottom-6 sm:right-6 flex items-center justify-start h-12 w-12 sm:h-[60px] sm:w-[60px] hover:w-[220px] focus:w-[220px] active:w-[220px] px-3 sm:px-[18px] rounded-full text-lg font-bold shadow-2xl z-10 overflow-hidden group transition-all duration-300 outline-none ${!isSystemHardwareEnabled ? 'bg-gray-700 text-gray-500 cursor-not-allowed opacity-50' :
              cameraActive ? 'bg-black/60 hover:bg-gray-800 focus:bg-gray-800 active:bg-gray-800 text-white backdrop-blur-md border border-gray-600' : 'bg-green-600 hover:bg-green-700 focus:bg-green-700 active:bg-green-700 text-white'
            }`}
        >
          {!isSystemHardwareEnabled ? (
            <><AlertOctagon size={24} className="shrink-0 text-red-400 pointer-events-none" /><span className="opacity-0 group-hover:opacity-100 group-focus:opacity-100 group-active:opacity-100 ml-3 whitespace-nowrap transition-opacity duration-300">Hardware Locked</span></>
          ) : cameraActive ? (
            <><CameraOff size={24} className="shrink-0 text-red-400 pointer-events-none" /><span className="opacity-0 group-hover:opacity-100 group-focus:opacity-100 group-active:opacity-100 ml-3 whitespace-nowrap transition-opacity duration-300">Matikan</span></>
          ) : (
            <><Camera size={24} className="shrink-0 pointer-events-none" /><span className="opacity-0 group-hover:opacity-100 group-focus:opacity-100 group-active:opacity-100 ml-3 whitespace-nowrap transition-opacity duration-300">Nyalakan</span></>
          )}
        </button>
      </div>

      {/* KANAN: PANEL KONTROL — mentok kanan, side-by-side untuk tablet & desktop */}
      <div className={`w-full lg:w-2/5 lg:h-full flex flex-col gap-3 lg:gap-4 overflow-y-auto lg:pr-1 custom-scrollbar ${isControlsDisabled ? 'opacity-50 pointer-events-none grayscale-[50%]' : ''}`}>

        {/* ROOM STATE PANEL (Informasi Sesi di Luar Video) */}
        {roomState && (
          <div data-tour="live-room" className={`p-4 rounded-2xl border shrink-0 ${themeClasses.panel}`}>
            <h3 className={`text-sm font-bold uppercase tracking-wider mb-3 ${themeClasses.text}`}>Sesi Aktif</h3>
            <div className="flex flex-col gap-2">
              <div className={`flex justify-between items-center p-2 rounded-lg border ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50 border-gray-200'}`}>
                <span className="text-xs font-bold text-blue-500">PILOT</span>
                <span className={`text-xs font-mono font-bold ${themeClasses.text}`}>{roomState.pilot?.username || '-'}</span>
              </div>
              <div className={`flex justify-between items-start p-2 rounded-lg border ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50 border-gray-200'}`}>
                <span className="text-xs font-bold text-gray-500">SPECTATORS</span>
                <div className={`text-xs font-mono font-bold text-right ${themeClasses.text}`}>
                  {roomState.spectators && roomState.spectators.length > 0
                    ? roomState.spectators.map((s: any, i: number) => <div key={i}>{s.username}</div>)
                    : '-'}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* 1. KENDALI MOTOR */}
        <div data-tour="live-motor" className={`p-4 rounded-2xl border shrink-0 ${themeClasses.panel} relative`}>
          {isSpectator && (
            <div className="absolute top-2 right-2 px-3 py-1 bg-blue-500/20 text-blue-400 rounded-full text-xs font-bold border border-blue-500/30">
              Mode Penonton
            </div>
          )}
          <div className="flex items-center justify-between mb-4">
            <h3 className={`text-sm font-bold uppercase tracking-wider ${themeClasses.text}`}>Kendali Motor</h3>
            <div className="flex items-center space-x-2">
              <button
                disabled={!isSystemHardwareEnabled}
                onClick={() => {
                  showToast('Perintah Homing Dikirim! Mengembalikan CNC ke (0,0,0)', 'info');
                  setMotorPos({ x: 0, y: 0, z: 0 });
                  if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                    wsRef.current.send(JSON.stringify({ action: "HOMING" }));
                  } else {
                    api.post('/api/hardware/motor/home');
                  }
                }}
                className="px-3 py-1.5 bg-red-500/10 text-red-500 border border-red-500/30 rounded-lg flex items-center text-xs font-bold hover:bg-red-500 hover:text-white transition-all disabled:opacity-30 active:scale-95"
              >
                <RotateCcw size={14} className="mr-1" /> TO ZERO
              </button>
              <div className={`flex rounded-lg border p-1 ${isDarkMode ? 'border-gray-700 bg-gray-950' : 'border-gray-300 bg-gray-100'}`}>
                <button aria-label="Mode D-Pad" onClick={() => setControlMode('dpad')} className={`p-1.5 rounded-md ${controlMode === 'dpad' ? 'bg-blue-500 text-white' : themeClasses.textMuted}`}><MousePointerSquareDashed size={16} /></button>
                <button aria-label="Mode joystick" onClick={() => setControlMode('joystick')} className={`p-1.5 rounded-md ${controlMode === 'joystick' ? 'bg-blue-500 text-white' : themeClasses.textMuted}`}><Gamepad2 size={16} /></button>
              </div>
            </div>
          </div>

          <div className="flex gap-4">
            <div className="flex-1 relative">
              <div className="flex items-center justify-between mb-2">
                <span className={`text-[10px] font-bold ${themeClasses.textMuted}`}>MEJA (X/Y)</span>
                <div className="flex items-center">
                  <input aria-label="Step X/Y"
                    type="number"
                    readOnly={globalVirtualKeyboard}
                    value={xyStepValue}
                    onChange={(e) => setXyStepValue(e.target.value)}
                    onClick={() => triggerKeypad('Step X/Y', xyStepValue, setXyStepValue)}
                    className={`w-12 h-6 px-1 text-center rounded-l border text-xs font-bold shadow-inner outline-none ${themeClasses.input}`}
                  />
                  <select aria-label="Satuan langkah X/Y" value={xyStepUnit} onChange={(e) => setXyStepUnit(e.target.value as 'mm' | 'inch')} className={`h-6 px-1 rounded-r border-y border-r text-[10px] font-bold cursor-pointer outline-none ${themeClasses.input}`}>
                    <option value="mm">mm</option><option value="inch">in</option>
                  </select>
                </div>
              </div>

              {controlMode === 'dpad' ? (
                <div className="grid grid-cols-3 gap-1 aspect-square">
                  <div />
                  <button aria-label="Gerak Y-" onClick={() => sendMotorCommand('Y', '-')} disabled={isControlsDisabled} className={`rounded-xl border flex items-center justify-center shadow-sm active:scale-95 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed ${themeClasses.btnTouch}`}><ArrowUp size={24} /></button>
                  <div />
                  <button aria-label="Gerak X-" onClick={() => sendMotorCommand('X', '-')} disabled={isControlsDisabled} className={`rounded-xl border flex items-center justify-center shadow-sm active:scale-95 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed ${themeClasses.btnTouch}`}><ArrowLeft size={24} /></button>
                  <button aria-label="Unlock GRBL" onClick={() => api.post('/api/hardware/motor/unlock')} title="Unlock GRBL" disabled={isControlsDisabled} className="rounded-full border-2 border-blue-500/50 bg-blue-500/10 text-blue-500 flex items-center justify-center active:scale-95 cursor-pointer disabled:opacity-30"><Crosshair size={20} /></button>
                  <button aria-label="Gerak X+" onClick={() => sendMotorCommand('X', '+')} disabled={isControlsDisabled} className={`rounded-xl border flex items-center justify-center shadow-sm active:scale-95 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed ${themeClasses.btnTouch}`}><ArrowRight size={24} /></button>
                  <div />
                  <button aria-label="Gerak Y+" onClick={() => sendMotorCommand('Y', '+')} disabled={isControlsDisabled} className={`rounded-xl border flex items-center justify-center shadow-sm active:scale-95 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed ${themeClasses.btnTouch}`}><ArrowDown size={24} /></button>
                  <div />
                </div>
              ) : (
                <div
                  className={`w-full aspect-square rounded-full border-4 flex flex-col items-center justify-center relative touch-none select-none transition-all ${!isControlsDisabled ? 'border-gray-600/30 bg-black/20 hover:border-blue-500/50 cursor-grab active:cursor-grabbing shadow-inner' : 'border-red-900/30 bg-red-950/20 opacity-50 cursor-not-allowed'}`}
                  onPointerDown={(e) => {
                    if (isControlsDisabled) return;
                    joystickActiveRef.current = true;
                    e.currentTarget.setPointerCapture(e.pointerId);
                  }}
                  onPointerMove={(e) => {
                    if (!joystickActiveRef.current) return;
                    const rect = e.currentTarget.getBoundingClientRect();
                    const x = (e.clientX - (rect.left + rect.width / 2)) / (rect.width / 2);
                    const y = (e.clientY - (rect.top + rect.height / 2)) / (rect.height / 2);
                    const nextVector = { x: Math.max(-1, Math.min(1, x)), y: Math.max(-1, Math.min(1, y)) };
                    joystickVectorRef.current = nextVector;
                    setJoystickVector(nextVector);
                  }}
                  onPointerUp={async (e) => {
                    if (!joystickActiveRef.current) return;
                    joystickActiveRef.current = false;
                    e.currentTarget.releasePointerCapture(e.pointerId);

                    const { x, y } = joystickVectorRef.current;
                    const threshold = 0.28;
                    const absX = Math.abs(x);
                    const absY = Math.abs(y);

                    if (absX > threshold || absY > threshold) {
                      if (absX >= absY) {
                        await sendMotorCommand('X', x >= 0 ? '+' : '-');
                      } else {
                        await sendMotorCommand('Y', y <= 0 ? '-' : '+');
                      }
                    }

                    joystickVectorRef.current = { x: 0, y: 0 };
                    setJoystickVector({ x: 0, y: 0 });
                  }}
                >
                  <div className="w-16 h-16 rounded-full bg-blue-500 flex items-center justify-center text-white shadow-lg transition-transform" style={{ transform: `translate(${joystickVector.x * 32}px, ${joystickVector.y * 32}px)` }}>
                    <Move size={24} />
                  </div>

                  <div className={`absolute bottom-6 left-1/2 transform -translate-x-1/2 text-xs font-bold ${isSystemHardwareEnabled ? (joystickActiveRef.current ? 'text-blue-400' : themeClasses.textMuted) : 'text-red-400'}`}>
                    {isSystemHardwareEnabled
                      ? (joystickActiveRef.current ? t('cameraMoving') : t('dragToMove'))
                      : t('panTiltLocked')}
                  </div>
                </div>
              )}
            </div>

            {currentUserRole === 'ADMIN' && streamRole !== 'PILOT' && streamRole !== 'DISCONNECTED' && (
              <button aria-label="Ambil Alih Kendali (Admin)"
                onClick={handleTakeover}
                className="ml-auto flex flex-col items-center justify-center gap-1.5 p-3 rounded-xl bg-pink-500/20 text-pink-400 hover:bg-pink-500 hover:text-white transition-all shadow-[0_0_15px_rgba(236,72,153,0.3)] border border-pink-500/50 hover:scale-105 group"
                title="Ambil Alih Kendali (Admin)"
              >
                <AlertOctagon className="w-6 h-6 group-hover:animate-bounce" />
                <span className="text-xs font-semibold whitespace-nowrap">Takeover</span>
              </button>
            )}

            <div className="w-28 sm:w-32 flex flex-col shrink-0">
              <div className="flex flex-col mb-2">
                <span className={`text-[10px] font-bold mb-1 truncate ${themeClasses.textMuted}`}>FOKUS (Z)</span>
                <div className="flex items-center">
                  <input aria-label="Step Z (Pulse)"
                    type="number"
                    readOnly={globalVirtualKeyboard}
                    value={zStepValue}
                    onChange={(e) => setZStepValue(e.target.value)}
                    onClick={() => triggerKeypad('Step Z (Pulse)', zStepValue, setZStepValue)}
                    className={`w-full min-w-0 h-6 px-1.5 text-center rounded-l border text-xs font-bold shadow-inner outline-none ${themeClasses.input}`}
                  />
                  <span className={`h-6 px-2 flex items-center justify-center rounded-r border-y border-r text-[10px] font-bold shrink-0 ${isDarkMode ? 'bg-gray-800 border-gray-700 text-gray-300' : 'bg-gray-200 border-gray-300 text-gray-700'}`}>stp</span>
                </div>
              </div>
              <div className="flex flex-col gap-2 flex-1">
                <button aria-label="Gerak Z+" onClick={() => sendMotorCommand('Z', '+')} disabled={isControlsDisabled} className={`flex-1 rounded-xl border flex flex-col items-center justify-center shadow-sm active:scale-95 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed ${themeClasses.btnTouch}`}><ArrowUp size={24} className="text-blue-500" /><span className="text-[10px] font-bold mt-1">NAIK</span></button>
                <button aria-label="Gerak Z-" onClick={() => sendMotorCommand('Z', '-')} disabled={isControlsDisabled} className={`flex-1 rounded-xl border flex flex-col items-center justify-center shadow-sm active:scale-95 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed ${themeClasses.btnTouch}`}><ArrowDown size={24} className="text-blue-500" /><span className="text-[10px] font-bold mt-1">TURUN</span></button>
              </div>
            </div>
          </div>
        </div>

        {/* 1.5. KONTROL KOORDINAT ABSOLUT */}
        <div className={`p-4 rounded-2xl border shrink-0 ${themeClasses.panel} relative`}>
          <div className="flex items-center justify-between mb-4">
            <h3 className={`text-sm font-bold uppercase tracking-wider ${themeClasses.text}`}>Go-To Coordinate</h3>
          </div>
          <div className="flex gap-2 items-end">
            <div className="flex flex-col flex-1">
              <span className={`text-[10px] font-bold mb-1 ${themeClasses.textMuted}`}>X (mm)</span>
              <input aria-label="Koordinat X"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={targetX}
                onChange={(e) => setTargetX(e.target.value)}
                onClick={() => triggerKeypad('Koordinat X', targetX, setTargetX)}
                className={`w-full h-8 px-2 rounded border text-sm font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex flex-col flex-1">
              <span className={`text-[10px] font-bold mb-1 ${themeClasses.textMuted}`}>Y (mm)</span>
              <input aria-label="Koordinat Y"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={targetY}
                onChange={(e) => setTargetY(e.target.value)}
                onClick={() => triggerKeypad('Koordinat Y', targetY, setTargetY)}
                className={`w-full h-8 px-2 rounded border text-sm font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex flex-col flex-1">
              <span className={`text-[10px] font-bold mb-1 ${themeClasses.textMuted}`}>Z (stp)</span>
              <input aria-label="Koordinat Z"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={targetZ}
                onChange={(e) => setTargetZ(e.target.value)}
                onClick={() => triggerKeypad('Koordinat Z', targetZ, setTargetZ)}
                className={`w-full h-8 px-2 rounded border text-sm font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <button
              disabled={isControlsDisabled}
              onClick={handleGoToCoordinates}
              className={`h-8 px-4 rounded-lg bg-blue-600 text-white font-bold text-xs hover:bg-blue-700 transition-colors disabled:opacity-30 disabled:hover:bg-blue-600 shrink-0`}
            >
              GO
            </button>
          </div>
        </div>

        {/* 2. PENGATURAN KAMERA (IMX477) */}
        <div data-tour="live-camera" className={`p-4 rounded-2xl border shrink-0 ${themeClasses.panel}`}>
          <div className="flex items-center justify-between mb-4">
            <h3 className={`text-sm font-bold uppercase tracking-wider flex items-center ${themeClasses.text}`}>
              <Aperture size={16} className="mr-2 text-purple-400" /> {t('cameraParams')}
            </h3>
            <div className="flex space-x-2">
              {currentUserRole === 'ADMIN' && <button onClick={handleDefaultCamera} className="bg-gray-600 hover:bg-gray-700 text-white px-2 py-1.5 rounded-lg text-[10px] font-bold shadow-sm active:scale-95 transition-colors">{t('default')}</button>}
              <button onClick={handleApplyCameraSettings} className="bg-purple-600 hover:bg-purple-700 text-white px-3 py-1.5 rounded-lg flex items-center text-[10px] font-bold shadow-sm active:scale-95 transition-colors"><Save size={14} className="mr-1" /> {t('apply')}</button>
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Target FPS <span className="text-[9px]">(1-60)</span></span>
              <input aria-label="Target FPS"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={targetFps}
                onChange={(e) => {
                  setTargetFps(e.target.value);
                  if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                    wsRef.current.send(JSON.stringify({ action: "SET_FPS", fps: parseInt(e.target.value) || 30 }));
                  }
                }}
                onClick={() => triggerKeypad('Target FPS', targetFps, setTargetFps)}
                className={`w-20 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Shutter Speed <span className="text-[9px]">(µs)</span></span>
              <input aria-label="Shutter (µs)"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={shutterSpeed}
                onChange={(e) => setShutterSpeed(e.target.value)}
                onClick={() => triggerKeypad('Shutter (µs)', shutterSpeed, setShutterSpeed)}
                className={`w-20 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Sensor Gain <span className="text-[9px]">(ISO)</span></span>
              <input aria-label="ISO"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={iso}
                onChange={(e) => setIso(e.target.value)}
                onClick={() => triggerKeypad('ISO', iso, setIso)}
                className={`w-20 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            {activeCam && (
              <p className={`text-[10px] leading-snug ${themeClasses.textMuted}`}>
                Aktif di kamera: shutter {activeCam.shutter_us ? `${activeCam.shutter_us} µs` : 'otomatis'}, ISO {activeCam.iso ?? 'otomatis'}.
              </p>
            )}
          </div>
        </div>

        {/* 3. PARAMETER CNC */}
        <div data-tour="live-cnc" className={`p-4 rounded-2xl border shrink-0 ${themeClasses.panel}`}>
          <div className="flex items-center justify-between mb-4">
            <h3 className={`text-sm font-bold uppercase tracking-wider ${themeClasses.text}`}>{t('cncParams')}</h3>
            <div className="flex space-x-2">
              <button onClick={handleDefaultParams} className="bg-gray-600 hover:bg-gray-700 text-white px-2 py-1.5 rounded-lg text-[10px] font-bold shadow-sm active:scale-95 transition-colors">{t('default')}</button>
              <button
                onClick={sendCncSettings}
                disabled={currentUserRole !== 'ADMIN'}
                title={currentUserRole !== 'ADMIN' ? 'Setelan CNC hanya untuk Admin' : undefined}
                className="disabled:opacity-40 disabled:cursor-not-allowed bg-blue-600 hover:bg-blue-700 text-white px-3 py-1.5 rounded-lg flex items-center text-[10px] font-bold shadow-sm active:scale-95 transition-colors"
              >
                <Save size={14} className="mr-1" /> {t('apply')}
              </button>
            </div>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Motor Speed / Feed <span className="text-[9px]">(mm/min)</span></span>
              <input aria-label="Feed Rate"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={feedRate}
                onChange={(e) => setFeedRate(e.target.value)}
                onClick={() => triggerKeypad('Feed Rate', feedRate, setFeedRate)}
                className={`w-16 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Backlash Y <span className="text-[9px]">(mm)</span></span>
              <input aria-label="Backlash Y"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={backlash}
                onChange={(e) => setBacklash(e.target.value)}
                onClick={() => triggerKeypad('Backlash Y', backlash, setBacklash)}
                className={`w-16 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Acceleration <span className="text-[9px]">(mm/s²)</span></span>
              <input aria-label="Acceleration"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={acceleration}
                onChange={(e) => setAcceleration(e.target.value)}
                onClick={() => triggerKeypad('Acceleration', acceleration, setAcceleration)}
                className={`w-16 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
            <div className="flex items-center justify-between">
              <span className={`text-xs font-medium ${themeClasses.textMuted}`}>Settle Time <span className="text-[9px]">(ms)</span></span>
              <input aria-label="Cam Delay (ms)"
                type="number"
                readOnly={globalVirtualKeyboard}
                value={settleTime}
                onChange={(e) => setSettleTime(e.target.value)}
                onClick={() => triggerKeypad('Cam Delay (ms)', settleTime, setSettleTime)}
                className={`w-16 h-8 px-2 text-right rounded-lg border font-mono font-bold outline-none ${themeClasses.input}`}
              />
            </div>
          </div>
        </div>

        {/* 4. STATUS HARDWARE BAR */}
        <div className={`p-4 rounded-2xl border shrink-0 mb-4 ${themeClasses.panel}`}>
          <div className="flex items-center justify-between mb-3">
            <h3 className={`text-sm font-bold uppercase tracking-wider ${themeClasses.text}`}>{t('systemStatus')}</h3>
            <button onClick={() => setShowFpsGraph(!showFpsGraph)} className={`px-2 py-1 rounded-lg text-[10px] font-bold flex items-center shadow-sm active:scale-95 transition-colors ${showFpsGraph ? 'bg-blue-600 text-white' : 'bg-gray-600 hover:bg-gray-700 text-white'}`}>
              <Activity size={12} className="mr-1" /> FPS GRAPH
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3 mb-3">
            <div className={`p-3 rounded-xl border ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50'}`}>
              <div className="flex items-center mb-1"><Thermometer size={14} className="text-orange-400 mr-2" /><span className={`text-[10px] font-bold uppercase ${themeClasses.textMuted}`}>CPU Temp</span></div>
              <div className={`text-sm font-bold font-mono ${jetsonTemperatures.cpu && jetsonTemperatures.cpu > 75 ? 'text-red-500' : themeClasses.text}`}>{jetsonTemperatures.cpu !== null ? `${jetsonTemperatures.cpu.toFixed(1)}°C` : 'N/A'}</div>
            </div>
            <div className={`p-3 rounded-xl border ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50'}`}>
              <div className="flex items-center mb-1"><Thermometer size={14} className="text-orange-400 mr-2" /><span className={`text-[10px] font-bold uppercase ${themeClasses.textMuted}`}>GPU Temp</span></div>
              <div className={`text-sm font-bold font-mono ${jetsonTemperatures.gpu && jetsonTemperatures.gpu > 75 ? 'text-red-500' : themeClasses.text}`}>{jetsonTemperatures.gpu !== null ? `${jetsonTemperatures.gpu.toFixed(1)}°C` : 'N/A'}</div>
            </div>
            <div className={`col-span-2 p-3 rounded-xl border ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50'}`}>
              <div className="flex items-center mb-1"><Settings size={14} className="text-green-500 mr-2" /><span className={`text-[10px] font-bold uppercase ${themeClasses.textMuted}`}>Limit Switch</span></div>
              <div className={`text-sm font-bold font-mono ${limitSwitchState !== 'N/A' ? 'text-green-500' : themeClasses.textMuted}`}>{limitSwitchState}</div>
            </div>
          </div>

          {/* FPS GRAPH AREA */}
          {showFpsGraph && (
            <div className={`p-3 rounded-xl border flex flex-col h-24 ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50'}`}>
              <div className="flex justify-between items-center mb-2">
                <span className={`text-[10px] font-bold uppercase ${themeClasses.textMuted}`}>Network Stream FPS</span>
                <span className="text-xs font-mono font-bold text-blue-500">{actualFps} FPS</span>
              </div>
              <svg viewBox="0 0 100 40" className="w-full h-full text-blue-500 overflow-visible" preserveAspectRatio="none">
                <polyline
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  points={generateFpsSvgPoints()}
                />
                <polyline
                  fill="url(#fpsGradient)"
                  stroke="none"
                  points={`0,40 ${generateFpsSvgPoints()} 100,40`}
                />
                <defs>
                  <linearGradient id="fpsGradient" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="0%" stopColor="currentColor" stopOpacity="0.5" />
                    <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
                  </linearGradient>
                </defs>
              </svg>
            </div>
          )}

          <div className={`col-span-2 p-3 rounded-xl border flex justify-between items-center ${isDarkMode ? 'bg-gray-800 border-gray-700' : 'bg-gray-50'}`}>
            <div className="flex items-center">
              <Activity size={14} className="text-blue-400 mr-2" />
              <span className={`text-[10px] font-bold uppercase ${themeClasses.textMuted}`}>Status GRBL ({lastEchoGCode})</span>
            </div>
            <div className="px-3 py-1 bg-blue-500/20 text-blue-500 rounded-lg text-[10px] font-bold uppercase">{grblStatus}</div>
          </div>
        </div>

        {/* 5. SOFT LIMIT SWITCH */}
        <div className={`p-4 rounded-2xl border shrink-0 mb-4 ${themeClasses.panel}`}>
          <div className="flex items-center justify-between mb-3">
            <h3 className={`text-sm font-bold uppercase tracking-wider flex items-center ${themeClasses.text}`}>
              <Ban size={16} className="mr-2 text-red-400" /> Soft Limit Switch
            </h3>
            <label className="flex items-center gap-2 cursor-pointer">
              <span className={`text-[10px] font-bold ${themeClasses.textMuted}`}>{softLimitEnabled ? 'AKTIF' : 'NONAKTIF'}</span>
              <input aria-label="Aktifkan soft limit"
                type="checkbox"
                checked={softLimitEnabled}
                disabled={currentUserRole !== 'ADMIN'}
                onChange={(e) => { setSoftLimitEnabled(e.target.checked); applySoftLimits(e.target.checked); }}
                className="w-9 h-5 rounded-full appearance-none bg-gray-500 checked:bg-red-500 relative transition-colors cursor-pointer
                           before:content-[''] before:absolute before:top-0.5 before:left-0.5 before:w-4 before:h-4 before:bg-white before:rounded-full before:transition-transform checked:before:translate-x-4"
              />
            </label>
          </div>

          <p className={`text-[10px] mb-3 ${themeClasses.textMuted}`}>
            Kosongkan = tanpa batas. Saat aktif, motor berhenti tepat di batas dan tidak bisa didorong lewat.
          </p>

          <div className="space-y-2">
            {(['X', 'Y', 'Z'] as const).map((ax) => {
              const minKey = (ax.toLowerCase() + 'Min') as keyof typeof softLimit;
              const maxKey = (ax.toLowerCase() + 'Max') as keyof typeof softLimit;
              const unit = ax === 'Z' ? 'stp' : 'mm';
              return (
                <div key={ax} className="flex items-center gap-2">
                  <span className={`w-4 text-xs font-bold ${ax === 'X' ? 'text-red-400' : ax === 'Y' ? 'text-green-400' : 'text-blue-400'}`}>{ax}</span>
                  <div className="flex items-center gap-1 flex-1">
                    <input aria-label={`Batas bawah ${ax}`}
                      type="number" placeholder="-∞" value={softLimit[minKey]}
                      onChange={(e) => setSoftLimit(p => ({ ...p, [minKey]: e.target.value }))}
                      className={`w-full h-8 px-2 text-right rounded border text-xs font-bold outline-none ${themeClasses.input} ${atLimit['-' + ax] ? 'ring-2 ring-red-500' : ''}`}
                    />
                    <span className={`text-[9px] ${themeClasses.textMuted}`}>≤ {motorPos[ax.toLowerCase() as 'x'|'y'|'z']} ≤</span>
                    <input aria-label={`Batas atas ${ax}`}
                      type="number" placeholder="+∞" value={softLimit[maxKey]}
                      onChange={(e) => setSoftLimit(p => ({ ...p, [maxKey]: e.target.value }))}
                      className={`w-full h-8 px-2 text-right rounded border text-xs font-bold outline-none ${themeClasses.input} ${atLimit['+' + ax] ? 'ring-2 ring-red-500' : ''}`}
                    />
                    <span className={`text-[9px] w-6 ${themeClasses.textMuted}`}>{unit}</span>
                  </div>
                </div>
              );
            })}
          </div>

          <button
            onClick={() => applySoftLimits(softLimitEnabled)}
            disabled={currentUserRole !== 'ADMIN'}
            title={currentUserRole !== 'ADMIN' ? 'Soft limit hanya untuk Admin' : undefined}
            className="disabled:opacity-40 disabled:cursor-not-allowed mt-3 w-full py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-bold flex items-center justify-center active:scale-95 transition-colors"
          >
            <Save size={14} className="mr-1" /> Terapkan Batas ke Jetson
          </button>

          {softLimitEnabled && Object.entries(atLimit).some(([, v]) => v) && (
            <div className="mt-2 text-[10px] font-bold text-red-400 flex items-center">
              <AlertOctagon size={12} className="mr-1" />
              Menyentuh batas: {Object.entries(atLimit).filter(([, v]) => v).map(([k]) => k).join(', ')}
            </div>
          )}
        </div>

      </div>
    </div>
  );
}





