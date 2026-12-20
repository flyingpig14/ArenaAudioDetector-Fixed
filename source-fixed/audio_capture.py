# -*- coding: utf-8 -*-
"""
audio_capture.py —— 统一音频采集（WASAPI 环回 + 常规输入）
================================================================
两种采集后端：
  ① loopback（默认首选，pyaudiowpatch）：直接捕获“播放设备”的混音输出。
     只要游戏声音能从耳机/音箱听到就能抓到，无需立体声混音、无需 VB-CABLE、
     无需任何路由配置，也不需要管理员权限 —— 专门解决“抓不到游戏声”。
  ② input（sounddevice）：麦克风 / CABLE Output / 立体声混音等常规输入，
     打不开时自动回退系统默认输入。

统一输出：单声道 float32、约 chunk_ms 的数据块，经队列交给识别线程。
"""

import queue
import threading
import time
import numpy as np


# --------------------------------------------------------------------------
# 设备枚举
# --------------------------------------------------------------------------

def list_sources():
    """枚举全部可选音频源。
    返回 list[dict]：{kind, index, name, sr, channels, default}
    kind = "loopback"（播放设备环回）或 "input"（常规录音设备）
    """
    sources = []

    # ① 环回设备（pyaudiowpatch / WASAPI）
    try:
        import pyaudiowpatch as pyaudio
        p = pyaudio.PyAudio()
        try:
            default_lb = None
            try:
                default_lb = p.get_default_wasapi_loopback()
            except Exception:
                default_lb = None

            seen = set()
            for d in p.get_loopback_device_info_generator():
                idx = int(d["index"])
                if idx in seen:
                    continue
                seen.add(idx)
                is_default = bool(default_lb is not None
                                  and idx == int(default_lb["index"]))
                raw_name = d["name"].replace("[Loopback]", "").strip()
                sources.append({
                    "kind": "loopback",
                    "index": idx,
                    "name": raw_name,
                    "sr": int(d["defaultSampleRate"]),
                    "channels": int(d["maxInputChannels"]) or 2,
                    "default": is_default,
                })
        finally:
            p.terminate()
    except Exception as e:
        print("[audio] 环回设备枚举失败:", e)

    # 默认输出对应的环回排第一
    sources.sort(key=lambda s: 0 if s.get("default") else 1)

    # ② 常规输入设备（sounddevice）
    try:
        import sounddevice as sd
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0:
                sources.append({
                    "kind": "input",
                    "index": i,
                    "name": d["name"],
                    "sr": int(d["default_samplerate"]),
                    "channels": min(2, int(d["max_input_channels"])),
                    "default": False,
                })
    except Exception as e:
        print("[audio] 常规输入设备枚举失败:", e)

    return sources


def source_key(src):
    return "%s:%d" % (src["kind"], src["index"])


# --------------------------------------------------------------------------
# 统一采集器
# --------------------------------------------------------------------------

class AudioCapture:
    """Capture fixed-format mono chunks and expose capture health to the GUI.

    Reopening a stream never changes samplerate/channels: the guard and matcher
    already use those values. A fallback unable to accept that format must fail.
    """
    MAX_FAILURES = 5
    RETRY_DELAYS = (0.25, 0.5, 1.0, 2.0)
    STABLE_SECONDS = 5.0

    def __init__(self, source, chunk_ms=250, on_error=None):
        self.kind = source["kind"]
        self.device = source["index"]
        self.device_name = source["name"]
        self.samplerate = int(source["sr"])
        self.channels = max(1, int(source.get("channels") or 2))
        self.chunk_ms = chunk_ms
        self.chunk_size = int(self.samplerate * chunk_ms / 1000)
        self.q = queue.Queue(maxsize=200)
        self.running = False
        self.thread = None
        self.last_rms = 0.0
        self.on_error = on_error
        self.state = "stopped"
        self.last_error = None
        self.last_chunk_at = None
        self.chunk_count = 0
        self.stream_generation = 0
        self._stop_event = threading.Event()

    def start(self):
        # A timed-out stop must not allow a second capture worker to start.
        if self.thread and self.thread.is_alive():
            return
        self._stop_event.clear()
        self._clear_queue()
        self.running = True
        self.state = "starting"
        self.last_error = None
        self.last_chunk_at = None
        self.chunk_count = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self._stop_event.set()
        thread = self.thread
        if thread and thread is not threading.current_thread() and thread.is_alive():
            thread.join(timeout=2.0)
        if not thread or not thread.is_alive():
            self.thread = None
        self.state = "stopped"

    def _run(self):
        try:
            if self.kind == "loopback":
                self._loop_loopback()
            else:
                self._loop_input()
        except Exception as error:
            if not self._stop_event.is_set():
                self._report_error("采集线程异常: %s" % error)
        finally:
            self.running = False
            self.state = "stopped" if self._stop_event.is_set() else "error"

    def _report_error(self, message):
        self.last_error = str(message)
        if self.on_error:
            try:
                self.on_error(self.last_error)
            except Exception:
                pass

    def _stream_started(self):
        # The consumer can use the generation to discard its pre-gap context.
        self._clear_queue()
        self.stream_generation += 1
        self.state = "listening"
        self.last_error = None
        if self.on_error:
            try:
                self.on_error(None)
            except Exception:
                pass

    def _clear_queue(self):
        while True:
            try:
                self.q.get_nowait()
            except queue.Empty:
                return

    def get_audio_chunk(self, timeout=0.5):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return None

    def _emit(self, x):
        if not self.running or self._stop_event.is_set():
            return
        x = np.ascontiguousarray(x, dtype=np.float32)
        if not x.size:
            return
        self.last_rms = float(np.sqrt((x ** 2).mean() + 1e-12))
        self.last_chunk_at = time.monotonic()
        self.chunk_count += 1
        try:
            self.q.put_nowait(x.copy())
        except queue.Full:
            pass

    @staticmethod
    def _to_mono(data):
        if data.ndim > 1:
            data = data.mean(axis=1)
        return data

    @staticmethod
    def _device_label(info):
        return str(info["name"]).replace("[Loopback]", "").strip()

    def _loopback_candidates(self, p):
        # Never reuse a stale index blindly: after reconnect it can identify an
        # input device. Only devices returned by the loopback generator qualify.
        available = list(p.get_loopback_device_info_generator())
        named = [d for d in available
                 if self._device_label(d).casefold() == self.device_name.casefold()]
        named.sort(key=lambda d: int(d["index"]) != self.device)
        candidates = named[:1]
        try:
            default = p.get_default_wasapi_loopback()
            default_index = int(default["index"])
            default = next((d for d in available if int(d["index"]) == default_index), None)
            if default and all(int(d["index"]) != default_index for d in candidates):
                candidates.append(default)
        except Exception:
            pass
        return candidates

    def _loop_loopback(self):
        import pyaudiowpatch as pyaudio
        failures = 0
        ch, sr = self.channels, self.samplerate
        block = max(256, int(sr * self.chunk_ms / 1000))

        def callback(in_data, frame_count, time_info, status):
            if self._stop_event.is_set():
                return (None, pyaudio.paComplete)
            try:
                arr = np.frombuffer(in_data, dtype=np.float32)
                if ch > 1:
                    arr = arr.reshape(frame_count, ch)
                self._emit(self._to_mono(arr))
                return (None, pyaudio.paContinue)
            except Exception as error:
                self._report_error("环回音频回调失败: %s" % error)
                return (None, pyaudio.paAbort)

        while self.running and not self._stop_event.is_set():
            p = None
            try:
                # A fresh instance sees endpoints recreated during game launch.
                p = pyaudio.PyAudio()
                candidates = self._loopback_candidates(p)
                if not candidates:
                    self._report_error("未找到可用的播放设备环回，正在尝试重新连接")
                for info in candidates:
                    if self._stop_event.is_set():
                        return
                    stream = None
                    opened = False
                    dev = int(info["index"])
                    try:
                        stream = p.open(format=pyaudio.paFloat32, channels=ch,
                                        rate=sr, input=True, input_device_index=dev,
                                        frames_per_buffer=block, stream_callback=callback,
                                        start=False)
                        if self._stop_event.is_set():
                            return
                        self.device = dev
                        self.device_name = self._device_label(info)
                        self._stream_started()
                        before_count = self.chunk_count
                        opened_at = time.monotonic()
                        stream.start_stream()
                        opened = True
                        while self.running and not self._stop_event.wait(0.05):
                            if not stream.is_active():
                                raise RuntimeError("音频流意外停止")
                            if (self.chunk_count > before_count and
                                    time.monotonic() - opened_at >= self.STABLE_SECONDS):
                                failures = 0
                        return
                    except Exception as error:
                        if self._stop_event.is_set():
                            return
                        self._report_error("环回设备 [%d] %s: %s" % (
                            dev, "采集中断" if opened else "打开失败", error))
                        # An established stream gets a fresh backend on retry.
                        # Default fallback remains for failed opens, as before.
                        if opened:
                            break
                    finally:
                        if stream is not None:
                            try:
                                stream.stop_stream()
                            except Exception:
                                pass
                            try:
                                stream.close()
                            except Exception:
                                pass
            except Exception as error:
                if not self._stop_event.is_set():
                    self._report_error("环回后端异常: %s" % error)
            finally:
                if p is not None:
                    try:
                        p.terminate()
                    except Exception:
                        pass
            if self._stop_event.is_set() or not self.running:
                return
            failures += 1
            if failures >= self.MAX_FAILURES:
                self._report_error("环回采集已停止：连续%d次连接失败或断流；请检查播放设备后重新开始监听" % failures)
                return
            self.state = "reconnecting"
            delay = self.RETRY_DELAYS[min(failures - 1, len(self.RETRY_DELAYS) - 1)]
            if self._stop_event.wait(delay):
                return

    def _loop_input(self):
        import sounddevice as sd

        def cb(indata, frames, t, status):
            self._emit(self._to_mono(indata.astype("float32")))

        candidates = [self.device]
        dflt = sd.default.device[0]
        if dflt not in candidates and dflt is not None:
            candidates.append(dflt)
        for dev in candidates:
            if self._stop_event.is_set():
                return
            try:
                with sd.InputStream(device=dev, channels=self.channels,
                                    samplerate=self.samplerate, blocksize=self.chunk_size,
                                    callback=cb, dtype="float32") as stream:
                    self.device = dev
                    try:
                        self.device_name = sd.query_devices(dev)["name"]
                    except Exception:
                        pass
                    self._stream_started()
                    while self.running and not self._stop_event.wait(0.05):
                        if not stream.active:
                            raise RuntimeError("音频流意外停止")
                    return
            except Exception as error:
                if self._stop_event.is_set():
                    return
                self._report_error("录音设备 [%d] 打开或采集失败: %s" % (dev, error))
        self._report_error("所有录音设备均不可用")
