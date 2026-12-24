"""Pure-stdlib 64-bit-safe Windows HID transport (SetupAPI + hid.dll + kernel32)."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from dataclasses import dataclass

from .layout_kd87a import PIDS, VID

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000

DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10

WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
ERROR_IO_PENDING = 997

INVALID_HANDLE_VALUE = wt.HANDLE(-1).value


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wt.DWORD),
        ("Reserved", ctypes.c_size_t),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wt.DWORD),
        ("VendorID", wt.USHORT),
        ("ProductID", wt.USHORT),
        ("VersionNumber", wt.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wt.USHORT),
        ("UsagePage", wt.USHORT),
        ("InputReportByteLength", wt.USHORT),
        ("OutputReportByteLength", wt.USHORT),
        ("FeatureReportByteLength", wt.USHORT),
        ("Reserved", wt.USHORT * 17),
        ("NumberLinkCollectionNodes", wt.USHORT),
        ("NumberInputButtonCaps", wt.USHORT),
        ("NumberInputValueCaps", wt.USHORT),
        ("NumberInputDataIndices", wt.USHORT),
        ("NumberOutputButtonCaps", wt.USHORT),
        ("NumberOutputValueCaps", wt.USHORT),
        ("NumberOutputDataIndices", wt.USHORT),
        ("NumberFeatureButtonCaps", wt.USHORT),
        ("NumberFeatureValueCaps", wt.USHORT),
        ("NumberFeatureDataIndices", wt.USHORT),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_size_t),
        ("InternalHigh", ctypes.c_size_t),
        ("Offset", wt.DWORD),
        ("OffsetHigh", wt.DWORD),
        ("hEvent", wt.HANDLE),
    ]


_setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
_hid = ctypes.WinDLL("hid", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_setupapi.SetupDiGetClassDevsW.restype = wt.HANDLE
_setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
_setupapi.SetupDiEnumDeviceInterfaces.restype = wt.BOOL
_setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)
]
_setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL
_setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    wt.HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p,
    wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p,
]
_setupapi.SetupDiDestroyDeviceInfoList.restype = wt.BOOL
_setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wt.HANDLE]

_kernel32.CreateFileW.restype = wt.HANDLE
_kernel32.CreateFileW.argtypes = [
    wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE
]
_kernel32.CloseHandle.restype = wt.BOOL
_kernel32.CloseHandle.argtypes = [wt.HANDLE]
_kernel32.ReadFile.restype = wt.BOOL
_kernel32.ReadFile.argtypes = [
    wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED)
]
_kernel32.WriteFile.restype = wt.BOOL
_kernel32.WriteFile.argtypes = [
    wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED)
]
_kernel32.CreateEventW.restype = wt.HANDLE
_kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
_kernel32.WaitForSingleObject.restype = wt.DWORD
_kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
_kernel32.GetOverlappedResult.restype = wt.BOOL
_kernel32.GetOverlappedResult.argtypes = [
    wt.HANDLE, ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wt.DWORD), wt.BOOL
]
_kernel32.CancelIoEx.restype = wt.BOOL
_kernel32.CancelIoEx.argtypes = [wt.HANDLE, ctypes.POINTER(OVERLAPPED)]

_hid.HidD_GetHidGuid.restype = None
_hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
_hid.HidD_GetAttributes.restype = wt.BOOL
_hid.HidD_GetAttributes.argtypes = [wt.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
_hid.HidD_GetProductString.restype = wt.BOOL
_hid.HidD_GetProductString.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetPreparsedData.restype = wt.BOOL
_hid.HidD_GetPreparsedData.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
_hid.HidD_FreePreparsedData.restype = wt.BOOL
_hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
_hid.HidP_GetCaps.restype = wt.LONG
_hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
_hid.HidD_SetFeature.restype = wt.BOOL
_hid.HidD_SetFeature.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
_hid.HidD_GetFeature.restype = wt.BOOL
_hid.HidD_GetFeature.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
_hid.HidD_FlushQueue.restype = wt.BOOL
_hid.HidD_FlushQueue.argtypes = [wt.HANDLE]


@dataclass(frozen=True)
class HidDeviceInfo:
    path: str
    vid: int
    pid: int
    product_name: str
    usage_page: int
    usage: int
    in_len: int
    out_len: int
    feat_len: int


def enumerate_devices(vid: int = VID, pids: tuple[int, ...] = PIDS) -> list[HidDeviceInfo]:
    """Enumerate matching HID collections without opening them for exclusive I/O."""
    guid = GUID()
    _hid.HidD_GetHidGuid(ctypes.byref(guid))
    hdev = _setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if not hdev or hdev == INVALID_HANDLE_VALUE:
        return []

    results: list[HidDeviceInfo] = []
    detail_cb = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
    did = SP_DEVICE_INTERFACE_DATA()
    did.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
    idx = 0
    try:
        while _setupapi.SetupDiEnumDeviceInterfaces(hdev, None, ctypes.byref(guid), idx, ctypes.byref(did)):
            idx += 1
            req = wt.DWORD(0)
            _setupapi.SetupDiGetDeviceInterfaceDetailW(hdev, ctypes.byref(did), None, 0, ctypes.byref(req), None)
            if req.value == 0:
                continue
            buf = ctypes.create_string_buffer(req.value)
            ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = detail_cb
            if not _setupapi.SetupDiGetDeviceInterfaceDetailW(
                hdev, ctypes.byref(did), buf, req.value, None, None
            ):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            # Fast pre-filter before calling CreateFileW on unrelated devices.
            pl = path.lower()
            if f"vid_{vid:04x}" not in pl:
                continue
            if not any(f"pid_{p:04x}" in pl for p in pids):
                continue

            h = _kernel32.CreateFileW(
                path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING, 0, None
            )
            if not h or h == INVALID_HANDLE_VALUE:
                continue
            try:
                attrs = HIDD_ATTRIBUTES()
                attrs.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
                if not _hid.HidD_GetAttributes(h, ctypes.byref(attrs)):
                    continue
                if attrs.VendorID != vid or attrs.ProductID not in pids:
                    continue
                prod_buf = ctypes.create_unicode_buffer(128)
                product = prod_buf.value if _hid.HidD_GetProductString(h, prod_buf, 256) else ""
                pp = ctypes.c_void_p()
                caps = HIDP_CAPS()
                if _hid.HidD_GetPreparsedData(h, ctypes.byref(pp)):
                    try:
                        _hid.HidP_GetCaps(pp, ctypes.byref(caps))
                    finally:
                        _hid.HidD_FreePreparsedData(pp)
                results.append(
                    HidDeviceInfo(
                        path=path,
                        vid=attrs.VendorID,
                        pid=attrs.ProductID,
                        product_name=product.strip(),
                        usage_page=caps.UsagePage,
                        usage=caps.Usage,
                        in_len=caps.InputReportByteLength,
                        out_len=caps.OutputReportByteLength,
                        feat_len=caps.FeatureReportByteLength,
                    )
                )
            finally:
                _kernel32.CloseHandle(h)
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(hdev)
    return results


class HidHandle:
    """Thin wrapper around a Windows HID handle supporting Feature and Overlapped I/O."""

    def __init__(self, path: str, overlapped: bool = False):
        self.path = path
        self.overlapped = overlapped
        flags = FILE_FLAG_OVERLAPPED if overlapped else 0
        h = _kernel32.CreateFileW(
            path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            flags,
            None,
        )
        if not h or h == INVALID_HANDLE_VALUE:
            err = ctypes.get_last_error()
            raise OSError(err, f"Не удалось открыть HID-интерфейс (Win32 {err}): {path}")
        self._handle: int | None = h

    @classmethod
    def open_control(cls, path: str) -> "HidHandle":
        return cls(path, overlapped=False)

    @classmethod
    def open_tft(cls, path: str) -> "HidHandle":
        return cls(path, overlapped=True)

    def close(self) -> None:
        if self._handle is not None:
            _kernel32.CloseHandle(self._handle)
            self._handle = None

    def __enter__(self) -> "HidHandle":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def _require_open(self) -> int:
        if self._handle is None:
            raise OSError("HID-интерфейс закрыт")
        return self._handle

    def flush_queue(self) -> None:
        h = self._require_open()
        _hid.HidD_FlushQueue(h)

    def send_feature(self, payload_64: bytes) -> None:
        h = self._require_open()
        if len(payload_64) != 64:
            raise ValueError(f"Feature payload должен быть 64 байта, получено {len(payload_64)}")
        buf = (ctypes.c_ubyte * 65)()
        buf[0] = 0x00
        ctypes.memmove(ctypes.byref(buf, 1), payload_64, 64)
        if not _hid.HidD_SetFeature(h, buf, 65):
            err = ctypes.get_last_error()
            raise OSError(err, f"HidD_SetFeature failed (Win32 {err})")

    def get_feature(self) -> bytes:
        h = self._require_open()
        buf = (ctypes.c_ubyte * 65)()
        buf[0] = 0x00
        if not _hid.HidD_GetFeature(h, buf, 65):
            err = ctypes.get_last_error()
            raise OSError(err, f"HidD_GetFeature failed (Win32 {err})")
        return bytes(buf[1:65])

    def write_chunk(self, chunk_4096: bytes, timeout_ms: int = 2000) -> None:
        h = self._require_open()
        if len(chunk_4096) != 4096:
            raise ValueError(f"TFT chunk должен быть 4096 байт, получено {len(chunk_4096)}")
        buf = (ctypes.c_ubyte * 4097)()
        buf[0] = 0x00
        ctypes.memmove(ctypes.byref(buf, 1), chunk_4096, 4096)
        self._overlapped_write(h, buf, 4097, timeout_ms)

    def read_ack(self, length: int = 65, timeout_ms: int = 1500) -> bytes | None:
        h = self._require_open()
        buf = (ctypes.c_ubyte * length)()
        ev = _kernel32.CreateEventW(None, True, False, None)
        if not ev:
            raise OSError(ctypes.get_last_error(), "CreateEventW failed")
        try:
            ov = OVERLAPPED()
            ov.hEvent = ev
            transferred = wt.DWORD(0)
            ok = _kernel32.ReadFile(h, buf, length, ctypes.byref(transferred), ctypes.byref(ov))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    raise OSError(err, f"ReadFile failed (Win32 {err})")
                wait = _kernel32.WaitForSingleObject(ev, timeout_ms)
                if wait == WAIT_TIMEOUT:
                    _kernel32.CancelIoEx(h, ctypes.byref(ov))
                    _kernel32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(transferred), True)
                    return None
                if wait != WAIT_OBJECT_0:
                    _kernel32.CancelIoEx(h, ctypes.byref(ov))
                    raise OSError(ctypes.get_last_error(), f"WaitForSingleObject failed ({wait})")
                if not _kernel32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(transferred), False):
                    err2 = ctypes.get_last_error()
                    raise OSError(err2, f"GetOverlappedResult read failed (Win32 {err2})")
            return bytes(buf[: transferred.value])
        finally:
            _kernel32.CloseHandle(ev)

    def _overlapped_write(self, h: int, buf, length: int, timeout_ms: int) -> None:
        ev = _kernel32.CreateEventW(None, True, False, None)
        if not ev:
            raise OSError(ctypes.get_last_error(), "CreateEventW failed")
        try:
            ov = OVERLAPPED()
            ov.hEvent = ev
            transferred = wt.DWORD(0)
            ok = _kernel32.WriteFile(h, buf, length, ctypes.byref(transferred), ctypes.byref(ov))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    raise OSError(err, f"WriteFile failed (Win32 {err})")
                wait = _kernel32.WaitForSingleObject(ev, timeout_ms)
                if wait == WAIT_TIMEOUT:
                    _kernel32.CancelIoEx(h, ctypes.byref(ov))
                    _kernel32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(transferred), True)
                    raise TimeoutError("Таймаут записи блока на экран клавиатуры")
                if wait != WAIT_OBJECT_0:
                    _kernel32.CancelIoEx(h, ctypes.byref(ov))
                    raise OSError(ctypes.get_last_error(), f"WaitForSingleObject write failed ({wait})")
                if not _kernel32.GetOverlappedResult(h, ctypes.byref(ov), ctypes.byref(transferred), False):
                    err2 = ctypes.get_last_error()
                    raise OSError(err2, f"GetOverlappedResult write failed (Win32 {err2})")
            if transferred.value != length:
                raise OSError(f"Записано {transferred.value} из {length} байт")
        finally:
            _kernel32.CloseHandle(ev)
