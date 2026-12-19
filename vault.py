"""Current Windows user only. No plaintext key in settings or subprocess arguments."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('ptr',c.POINTER(c.c_ubyte))]
def crypt(data,encrypt):
    raw=(c.c_ubyte*len(data)).from_buffer_copy(data)
    src=Blob(len(data),raw);dst=Blob()
    dll=c.WinDLL('crypt32',use_last_error=True)
    action=dll.CryptProtectData if encrypt else dll.CryptUnprotectData
    if not action(c.byref(src),None,None,None,None,1,c.byref(dst)):raise c.WinError(c.get_last_error())
    try:return c.string_at(dst.ptr,dst.size)
    finally:c.windll.kernel32.LocalFree(dst.ptr)
def path():
    return Path(os.getenv('STUDYPILOT_HOME') or Path(os.environ['LOCALAPPDATA'])/'StudyPilot')/'deepseek.dpapi'
def save(secret):
    f=path()
    if not secret:f.unlink(missing_ok=True);return
    tmp=f.with_suffix('.new')
    tmp.write_bytes(crypt(secret.encode(),True));tmp.replace(f)
def read():
    f=path()
    return crypt(f.read_bytes(),False).decode() if f.exists() else os.getenv('DEEPSEEK_API_KEY','')
