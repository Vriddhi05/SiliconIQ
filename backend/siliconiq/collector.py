"""Hardware detection. A metric is None when NVML does not support it."""
from datetime import datetime, timezone


def collect_nvidia() -> dict:
    try:
        import pynvml
        pynvml.nvmlInit()
    except Exception as exc:
        return {"mode": "simulation", "available": False, "reason": f"NVML unavailable: {type(exc).__name__}", "devices": []}
    devices = []
    try:
        for index in range(pynvml.nvmlDeviceGetCount()):
            handle = pynvml.nvmlDeviceGetHandleByIndex(index)
            def read(fn, *args):
                try: return fn(*args)
                except Exception: return None
            name = read(pynvml.nvmlDeviceGetName, handle)
            if isinstance(name, bytes): name = name.decode(errors="replace")
            mem = read(pynvml.nvmlDeviceGetMemoryInfo, handle)
            power = read(pynvml.nvmlDeviceGetPowerUsage, handle)
            devices.append({
                "index": index, "uuid": read(pynvml.nvmlDeviceGetUUID, handle), "model": name,
                "temperature_c": read(pynvml.nvmlDeviceGetTemperature, handle, pynvml.NVML_TEMPERATURE_GPU),
                "utilization_pct": (read(pynvml.nvmlDeviceGetUtilizationRates, handle).gpu if read(pynvml.nvmlDeviceGetUtilizationRates, handle) else None),
                "vram_used_bytes": mem.used if mem else None, "vram_total_bytes": mem.total if mem else None,
                "power_w": round(power/1000, 2) if power is not None else None,
                "clock_mhz": read(pynvml.nvmlDeviceGetClockInfo, handle, pynvml.NVML_CLOCK_SM),
                "ecc_correctable": read(pynvml.nvmlDeviceGetTotalEccErrors, handle, pynvml.NVML_MEMORY_ERROR_TYPE_CORRECTED, pynvml.NVML_VOLATILE_ECC),
                "ecc_uncorrectable": read(pynvml.nvmlDeviceGetTotalEccErrors, handle, pynvml.NVML_MEMORY_ERROR_TYPE_UNCORRECTED, pynvml.NVML_VOLATILE_ECC),
            })
    finally:
        try: pynvml.nvmlShutdown()
        except Exception: pass
    return {"mode": "hardware", "available": True, "captured_at": datetime.now(timezone.utc).isoformat(), "devices": devices}
