"""Loopback-only Ollama API, host inventory, and sampled resource telemetry."""

from __future__ import annotations

import csv
import http.client
import io
import json
import platform
import re
import subprocess
import threading
import time
import psutil

from .storage import canonical

HOST = "127.0.0.1"
PORT = 11434
SPECS = {
    "os": "Windows",
    "physical_cores": 6,
    "logical_processors": 12,
    "ram_gib_rounded": 31.84,
    "gpu_name": "NVIDIA GeForce RTX 3050",
    "vram_mib": 6144,
    "driver": "610.88",
    "ollama_server_version": "0.40.21",
}


class LocalError(RuntimeError):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class Ollama:
    """Fixed local endpoint; ignores proxies and never follows redirects."""

    def request(
        self, path: str, body: dict | None = None, *, timeout: float = 15
    ) -> dict:
        conn = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
        try:
            conn.request(
                "GET" if body is None else "POST",
                path,
                body=None if body is None else canonical(body),
                headers={"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            raw = response.read()
            try:
                payload = json.loads(raw)
            except (UnicodeError, ValueError) as exc:
                if response.status != 200:
                    raise LocalError("http_error", f"HTTP {response.status}") from exc
                raise LocalError(
                    "invalid_api_response", "Non-JSON API response"
                ) from exc
            if not isinstance(payload, dict):
                raise LocalError("invalid_api_response", "Expected API JSON object")
            if response.status != 200 or payload.get("error"):
                message = str(payload.get("error", f"HTTP {response.status}"))[:500]
                raise LocalError(classify(message), message)
            return payload
        except TimeoutError as exc:
            raise LocalError(
                "timeout", f"Ollama socket timeout ({timeout:g} s)"
            ) from exc
        except (OSError, http.client.HTTPException) as exc:
            raise LocalError("connection_error", type(exc).__name__) from exc
        finally:
            conn.close()

    def running(self) -> list[dict]:
        return self.request("/api/ps").get("models", [])

    def unload(self, model: str, timeout: float) -> None:
        self.request(
            "/api/generate", {"model": model, "keep_alive": 0}, timeout=timeout
        )
        deadline = time.monotonic() + 15
        while any(entry["name"] == model for entry in self.running()):
            if time.monotonic() >= deadline:
                raise LocalError("unload_failed", f"{model} is still loaded")
            time.sleep(0.25)


def classify(message: str) -> str:
    lowered = message.lower()
    if any(
        word in lowered
        for word in (
            "out of memory",
            "more system memory",
            "unable to allocate",
            "failed to allocate",
            "not enough memory",
            "oom",
        )
    ):
        return "out_of_memory"
    if "think" in lowered and ("support" in lowered or "invalid" in lowered):
        return "thinking_option_unsupported"
    if "model" in lowered and "not found" in lowered:
        return "model_not_installed"
    if any(
        word in lowered
        for word in ("context canceled", "deadline exceeded", "timed out")
    ):
        return "timeout"
    return "ollama_error"


def command(*args: str) -> str | None:
    try:
        return subprocess.check_output(
            args,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def number(text: str) -> int | None:
    try:
        return int(text.strip())
    except ValueError:
        return None


def nvidia(query: str, fields: str) -> list[list[str]] | None:
    text = command(
        "nvidia-smi", f"--query-{query}={fields}", "--format=csv,noheader,nounits"
    )
    return (
        list(csv.reader(io.StringIO(text), skipinitialspace=True))
        if text is not None
        else None
    )


def environment() -> dict:
    cpu = platform.processor() or None
    if platform.system() == "Windows":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    gpu = nvidia("gpu", "index,name,memory.total,driver_version")
    return {
        "os": platform.system(),
        "platform": platform.platform(),
        "cpu_name": cpu,
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_processors": psutil.cpu_count(),
        "ram_bytes": psutil.virtual_memory().total,
        "ram_gib_rounded": round(psutil.virtual_memory().total / 2**30, 2),
        "python": platform.python_version(),
        "psutil": psutil.__version__,
        "forge": command("forge", "--version"),
        "ollama_cli": command("ollama", "--version"),
        "gpus": [
            {
                "index": number(idx),
                "name": name,
                "vram_mib": number(mem),
                "driver": driver,
            }
            for idx, name, mem, driver in gpu or []
        ],
        "gpu_query_available": gpu is not None,
    }


def inventory(api: Ollama, models: list[str]) -> tuple[dict, dict]:
    server: dict = {
        "endpoint": f"http://{HOST}:{PORT}",
        "version": None,
        "error_type": None,
    }
    tags = {}
    try:
        server["version"] = api.request("/api/version")["version"]
        tags = {entry["name"]: entry for entry in api.request("/api/tags")["models"]}
    except LocalError as exc:
        server.update(error_type=exc.kind, error_detail=str(exc))
    result: dict = {
        "models": {},
        "excluded_16k_aliases": sorted(name for name in tags if "16k" in name.lower()),
    }
    for model in models:
        tag = tags.get(model, {})
        details = tag.get("details", {})
        entry = {
            "installed": bool(tag) if not server["error_type"] else None,
            "digest": tag.get("digest"),
            "size_bytes": tag.get("size"),
            "parameters": None,
            "parameter_size": details.get("parameter_size"),
            "architecture": None,
            "quantization": details.get("quantization_level"),
            "context_length": None,
            "capabilities": None,
            "model_default_num_ctx": None,
            "error_type": server["error_type"],
        }
        result["models"][model] = entry
        if not tag:
            entry["error_type"] = server["error_type"] or "model_not_installed"
            continue
        if tag.get("remote_host") or tag.get("remote_model") or not tag.get("size"):
            entry["error_type"] = "nonlocal_model"
            continue
        try:
            info = api.request("/api/show", {"model": model})
        except LocalError as exc:
            entry.update(error_type=exc.kind, error_detail=str(exc))
            continue
        if info.get("remote_host") or info.get("remote_model"):
            entry["error_type"] = "nonlocal_model"
            continue
        metadata = info.get("model_info", {})
        arch = metadata.get("general.architecture")
        ctx = re.search(r"(?m)^num_ctx\s+(\d+)", info.get("parameters") or "")
        entry.update(
            architecture=arch,
            parameters=metadata.get("general.parameter_count"),
            context_length=metadata.get(f"{arch}.context_length"),
            capabilities=info.get("capabilities"),
            model_default_num_ctx=int(ctx[1]) if ctx else None,
        )
    return server, result


def placement(models: list[dict], model: str) -> dict:
    entry = next((item for item in models if item["name"] == model), {})
    total, vram = entry.get("size"), entry.get("size_vram")
    device = None
    if total and vram is not None:
        device = "CPU" if vram == 0 else ("GPU" if vram >= total else "CPU+GPU")
    return {
        "processor": device,
        "resident_size_bytes": total,
        "resident_vram_bytes": vram,
        "effective_context_length": entry.get("context_length"),
    }


def _ollama_processes() -> dict[int, psutil.Process]:
    result = {}
    for process in psutil.process_iter(["name"]):
        name = (process.info["name"] or "").lower()
        if name not in {
            "ollama",
            "ollama.exe",
            "ollama_llama_server",
            "ollama_llama_server.exe",
        }:
            continue
        try:
            result.update(
                {
                    item.pid: item
                    for item in [process, *process.children(recursive=True)]
                }
            )
        except psutil.Error:
            continue
    return result


class Sampler:
    """System gauges plus Ollama process tree gauges; absent counters stay null."""

    def __init__(self, interval: float, gpu_present: bool) -> None:
        self.interval = interval
        self.gpu_present = gpu_present
        self.samples: list[dict] = []
        self.stop = threading.Event()
        self.worker = threading.Thread(target=self._collect, daemon=True)

    def __enter__(self) -> Sampler:
        self.worker.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop.set()
        self.worker.join()

    def _collect(self) -> None:
        started = time.monotonic()
        prev_cpu: dict[tuple[int, float], tuple[float, float]] = {}
        logical = psutil.cpu_count()
        psutil.cpu_percent()
        while not self.stop.is_set():
            now = time.monotonic()
            processes = _ollama_processes()
            rss, cpu_shares = [], []
            for pid, process in processes.items():
                try:
                    key = (pid, process.create_time())
                    times = process.cpu_times()
                    seconds = times.user + times.system
                    rss.append(process.memory_info().rss)
                except psutil.Error:
                    continue
                previous = prev_cpu.get(key)
                if previous and logical and now > previous[0]:
                    cpu_shares.append(
                        100 * (seconds - previous[1]) / (now - previous[0]) / logical
                    )
                prev_cpu[key] = (now, seconds)
            gpus = (
                nvidia("gpu", "index,utilization.gpu,memory.used")
                if self.gpu_present
                else None
            )
            apps = (
                nvidia("compute-apps", "pid,used_gpu_memory")
                if self.gpu_present
                else None
            )
            system_gpu = [
                {
                    "index": number(idx),
                    "gpu_percent": number(util),
                    "vram_mib": number(mem),
                }
                for idx, util, mem in (gpus or [])
            ]
            # Under Windows WDDM the process memory column can be unavailable.
            process_gpu = [
                number(row[1])
                for row in apps or []
                if len(row) == 2 and number(row[0]) in processes
            ]
            self.samples.append(
                {
                    "offset_s": now - started,
                    "system_cpu_percent": (
                        psutil.cpu_percent() if self.samples else None
                    ),
                    "system_ram_bytes": psutil.virtual_memory().used,
                    "system_gpus": system_gpu,
                    "ollama_pids": sorted(processes),
                    "ollama_cpu_percent": sum(cpu_shares) if cpu_shares else None,
                    "ollama_rss_bytes": sum(rss) if rss else None,
                    "ollama_vram_mib": (
                        sum(process_gpu)
                        if process_gpu and None not in process_gpu
                        else None
                    ),
                }
            )
            self.stop.wait(max(0, self.interval - (time.monotonic() - now)))

    def metrics(self) -> dict:
        def reduce(key: str, operation: object) -> float | int | None:
            return operation(
                (s[key] for s in self.samples if s[key] is not None), default=None
            )

        def gpu_values(key: str) -> list[int]:
            return [
                gpu[key]
                for s in self.samples
                for gpu in s["system_gpus"]
                if gpu[key] is not None
            ]

        system_cpu = [
            s["system_cpu_percent"]
            for s in self.samples
            if s["system_cpu_percent"] is not None
        ]
        process_cpu = [
            s["ollama_cpu_percent"]
            for s in self.samples
            if s["ollama_cpu_percent"] is not None
        ]
        gpu = gpu_values("gpu_percent")
        return {
            "resource_sample_interval_s": self.interval,
            "resource_sample_count": len(self.samples),
            "CPU_usage": sum(system_cpu) / len(system_cpu) if system_cpu else None,
            "RAM_peak": reduce("system_ram_bytes", max),
            "GPU_usage": sum(gpu) / len(gpu) if gpu else None,
            "VRAM_peak": max(gpu_values("vram_mib"), default=None),
            "ollama_CPU_usage": (
                sum(process_cpu) / len(process_cpu) if process_cpu else None
            ),
            "ollama_RAM_peak": reduce("ollama_rss_bytes", max),
            "ollama_GPU_usage": None,
            "ollama_VRAM_peak": reduce("ollama_vram_mib", max),
        }
