import ctypes
import os
from typing import Optional


class NvmlGpuTemp:
    """GPU die temperature read from the NVIDIA driver via NVML.

    The Dell AWCC WMI interface does not expose the GPU core sensor on all
    models (e.g. G15 with GTX 1650 exposes only a board sensor ~20 C cooler).
    NVML gives the same value as nvidia-smi. Returns None when unavailable so
    callers can fall back to the AWCC sensor.
    """

    _NVML_TEMPERATURE_GPU = 0

    def __init__(self) -> None:
        self._nvml = None
        self._handle = None
        self.gpuName: Optional[str] = None
        lib = self._loadLibrary()
        if lib is None:
            return
        try:
            lib.nvmlInit_v2.restype = ctypes.c_int
            if lib.nvmlInit_v2() != 0:
                return
            lib.nvmlDeviceGetHandleByIndex_v2.argtypes = [ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)]
            lib.nvmlDeviceGetHandleByIndex_v2.restype = ctypes.c_int
            handle = ctypes.c_void_p()
            if lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) != 0:
                lib.nvmlShutdown()
                return
            lib.nvmlDeviceGetTemperature.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(ctypes.c_uint)]
            lib.nvmlDeviceGetTemperature.restype = ctypes.c_int
            self._nvml = lib
            self._handle = handle
            try:
                lib.nvmlDeviceGetName.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint]
                lib.nvmlDeviceGetName.restype = ctypes.c_int
                name = ctypes.create_string_buffer(96)
                if lib.nvmlDeviceGetName(handle, name, len(name)) == 0:
                    self.gpuName = name.value.decode(errors='replace')
            except (AttributeError, OSError):
                pass
        except (AttributeError, OSError):
            self.close()

    @staticmethod
    def _loadLibrary():
        candidates = ['nvml.dll']
        systemRoot = os.environ.get('SystemRoot')
        if systemRoot:
            candidates.append(os.path.join(systemRoot, 'System32', 'nvml.dll'))
        for path in candidates:
            try:
                return ctypes.WinDLL(path)
            except OSError:
                continue
        return None

    @property
    def available(self) -> bool:
        return self._nvml is not None

    def getTemp(self) -> Optional[int]:
        if self._nvml is None:
            return None
        temp = ctypes.c_uint()
        if self._nvml.nvmlDeviceGetTemperature(self._handle, self._NVML_TEMPERATURE_GPU, ctypes.byref(temp)) != 0:
            return None
        return int(temp.value)

    def close(self) -> None:
        if self._nvml is not None:
            try:
                self._nvml.nvmlShutdown()
            except Exception:
                pass
        self._nvml = None
        self._handle = None
