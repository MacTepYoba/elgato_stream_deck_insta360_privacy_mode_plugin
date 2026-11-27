import ctypes as C
import contextlib
import logging
import re
import sys
import time
import uuid

log = logging.getLogger(__name__)
P = C.c_void_p
U32 = C.c_uint32
HR = C.c_int32
PP = C.POINTER(P)

class GUID(C.Structure):
    _fields_ = [('data1', U32), ('data2', C.c_uint16), ('data3', C.c_uint16), ('data4', C.c_ubyte * 8)]
    @classmethod
    def parse(cls, s):
        return cls.from_buffer_copy(uuid.UUID(s).bytes_le)

class KSNode(C.Structure):
    _fields_ = [('set', GUID), ('id', U32), ('flags', U32), ('node', U32), ('reserved', U32)]

XU2 = GUID.parse('E307E649-4618-A3FF-82FC-2D8B5F216773')
DEV_ENUM = GUID.parse('62BE5D10-60EB-11D0-BD3B-00A0C911CE86')
IID_ENUM = GUID.parse('29840822-5B84-11D0-BD3B-00A0C911CE86')
VIDEO = GUID.parse('860BB310-5D01-11D0-BD3B-00A0C911CE86')
IID_FILTER = GUID.parse('56A86895-0AD4-11CE-B03A-0020AF0BA770')
IID_TOPO = GUID.parse('720D4AC0-7533-11D0-A5D6-28DB04C10000')
IID_UNKNOWN = GUID.parse('00000000-0000-0000-C000-000000000046')
XU1 = GUID.parse('FAF1672D-B71B-4793-8C91-7B1C9B7F95F8')
XU3 = GUID.parse('A8BD5DF2-1A98-474E-8DD0-D92672D194FA')
IID_KS = GUID.parse('28F54685-06FD-11D2-B27A-00A0C9223196')
MODELS = {'4C01':'Insta360 Link','4C02':'Insta360 Link 2 Pro','4C03':'Insta360 Link 2C','4C04':'Insta360 Link 2','4C05':'Insta360 Link 2C Pro','4C06':'Insta360 Link 2 Pro'}
SUPPORTED = {'4C04'}

def camera_from_path(path):
    prefix = '@device:pnp:' + '\\\\?\\usb#'
    low = path.lower()
    if not low.startswith(prefix): return None
    parts = low[len(prefix):].split('#')
    if len(parts) < 3 or not parts[1]: return None
    m = re.fullmatch(r'vid_2e1a&pid_([0-9a-f]{4})(?:&rev_[0-9a-f]{4})?(?:&mi_00)?', parts[0])
    if not m or m[1].upper() not in MODELS: return None
    pid = m[1].upper()
    return {'path': path, 'pid': pid, 'name': MODELS[pid], 'hardware': 'USB\\' + parts[0].upper(), 'instance': 'USB\\' + parts[0].upper() + '\\' + parts[1].upper()}

PRIVACY_SELECTOR = 0x0F

def privacy_payload(enabled):
    return (2 if enabled else 0).to_bytes(2, 'little')

FUNC_SELECTOR = 0x1B
PRIVACY_BIT = 0x0800

def func_mask(data):
    if len(data) != 2: raise RuntimeError('Unexpected FUNC_ENABLE length')
    return int.from_bytes(data, 'little')

def updated_mask(data, enabled):
    value = func_mask(data)
    return ((value | PRIVACY_BIT) if enabled else (value & ~PRIVACY_BIT)).to_bytes(2, 'little')

IID_CAMERA_CONTROL = GUID.parse('C6E13370-30AC-11D0-A18C-00A0C9118956')

def native_privacy(filt):
    camera=P()
    try:
        camera=query(filt,IID_CAMERA_CONTROL)
        value,flags=HR(),HR()
        check(invoke(camera,5,(HR,P,P),8,C.byref(value),C.byref(flags)), 'IAMCameraControl.Get(Privacy)')
        if value.value not in (0,1): return None
        log.info('Standard CT_PRIVACY=%s flags=%s',value.value,flags.value)
        return bool(value.value)
    except (OSError,RuntimeError) as exc:
        log.info('Standard Privacy read unavailable: %s',exc)
        return None
    finally: release(camera)

LINK2_STATUS_SELECTOR = 0x02
LINK2_STATUS_LENGTH = 61
LINK2_STATUS_OFFSET = 54
LINK2_STATUS_MASK = 0x01

def link2_privacy(data):
    if not isinstance(data, (bytes, bytearray)) or len(data) != LINK2_STATUS_LENGTH:
        return None
    return bool(data[LINK2_STATUS_OFFSET] & LINK2_STATUS_MASK)

def snapshot(ks1,node1,ks2,node2,filt=None):
    mask = func_mask(read_sized(ks1,node1,XU1,FUNC_SELECTOR))
    raw = read_sized(ks2,node2,XU2,PRIVACY_SELECTOR)
    if len(raw) != 2: raise RuntimeError('Unexpected XU2/0x0F length')
    actual=None
    source='unavailable'
    registers={}
    if filt:
        try:
            packet=read_sized(ks1,node1,XU1,LINK2_STATUS_SELECTOR)
            registers['XU1/02']=packet.hex(' ')
            actual=link2_privacy(packet)
            if actual is not None:
                source='Link 2 XU1/02 byte 54 bit 0 (measured)'
                log.info('Link 2 Privacy: byte54=0x%02X enabled=%s',packet[LINK2_STATUS_OFFSET],actual)
            else:
                log.warning('Link 2 status length differs from measured layout: %d',len(packet))
        except (OSError,RuntimeError) as exc:
            log.warning('Link 2 Privacy status unavailable: %s',exc)
        if actual is None:
            actual=native_privacy(filt)
            if actual is not None: source='Standard CT_PRIVACY'
        for selector,size in ((0x0B,5),(0x0C,4)):
            try:
                if property_size(ks1,node1,XU1,selector) != size: continue
                value=read_sized(ks1,node1,XU1,selector)
                if len(value)==size: registers[f'XU1/{selector:02X}']=value.hex(' ')
            except (OSError,RuntimeError) as exc:
                log.info('Runtime register %02X unavailable: %s',selector,exc)
    state={'mask':mask,'bit11':bool(mask & PRIVACY_BIT),'runtime_registers':registers,
            'privacy_enabled':actual,'privacy_source':source,
            'register':raw.hex(' '),'sent':None}
    log.info('Privacy readback %r',state)
    return state

def send_property(ks,node,guid,selector,payload):
    log.info('SET node=%d GUID=%s selector=0x%02X payload=%s',node,guid_text(guid),selector,payload.hex(' '))
    hr,_,_=request(ks,node,guid,selector,2,len(payload),payload)
    check(hr, 'SET selector 0x%02X' % selector)


def check(hr, label):
    if hr < 0:
        raise OSError(f'{label}: HRESULT 0x{hr & 0xffffffff:08X}')
    return hr

def invoke(obj, slot, types, *args, ret=HR):
    if not obj: raise RuntimeError('NULL COM interface')
    table = C.cast(obj, C.POINTER(C.POINTER(P))).contents
    return C.WINFUNCTYPE(ret, P, *types)(table[slot])(obj, *args)

def release(obj):
    if obj: invoke(obj, 2, (), ret=U32)

def query(obj, iid):
    out = P()
    check(invoke(obj, 0, (P, PP), C.byref(iid), C.byref(out)), 'QueryInterface')
    return out

@contextlib.contextmanager
def com():
    if sys.platform != 'win32': raise RuntimeError('Windows 10/11 is required')
    ole = C.WinDLL('ole32')
    ole.CoInitializeEx.argtypes = [P, U32]; ole.CoInitializeEx.restype = HR
    ole.CoUninitialize.argtypes = []; ole.CoUninitialize.restype = None
    ole.CoCreateInstance.argtypes = [P, P, U32, P, PP]; ole.CoCreateInstance.restype = HR
    ole.CreateBindCtx.argtypes = [U32, PP]; ole.CreateBindCtx.restype = HR
    ole.CoTaskMemFree.argtypes = [P]; ole.CoTaskMemFree.restype = None
    check(ole.CoInitializeEx(None, 2), 'CoInitializeEx')
    try: yield ole
    finally: ole.CoUninitialize()

@contextlib.contextmanager
def monikers(ole):
    dev, enum, ctx = P(), P(), P()
    results = []
    try:
        check(ole.CoCreateInstance(C.byref(DEV_ENUM), None, 1, C.byref(IID_ENUM), C.byref(dev)), 'SystemDeviceEnum')
        hr = check(invoke(dev, 3, (P, PP, U32), C.byref(VIDEO), C.byref(enum), 0), 'CreateClassEnumerator')
        if hr == 1 or not enum:
            yield results; return
        check(ole.CreateBindCtx(0, C.byref(ctx)), 'CreateBindCtx')
        while True:
            mon, fetched = P(), U32()
            hr = check(invoke(enum, 3, (U32, PP, P), 1, C.byref(mon), C.byref(fetched)), 'IEnumMoniker.Next')
            if hr == 1 or not fetched.value:
                release(mon); break
            name = P()
            keep = False
            try:
                check(invoke(mon, 20, (P, P, PP), ctx, None, C.byref(name)), 'GetDisplayName')
                path = C.wstring_at(name) if name else ''
                cam = camera_from_path(path)
                if cam:
                    results.append((cam, mon, ctx)); keep = True
                else: log.debug('Skipped non-target moniker')
            except OSError as exc: log.warning('Moniker: %s', exc)
            finally:
                if name: ole.CoTaskMemFree(name)
                if not keep: release(mon)
        yield results
    finally:
        for _, mon, _ in results: release(mon)
        release(ctx); release(enum); release(dev)

def guid_text(guid):
    return str(uuid.UUID(bytes_le=bytes(guid))).upper()

def request(ks, node, guid, selector, flags, length, data=None):
    req = KSNode(guid, selector, 0x10000000 | flags, node, 0)
    buf = (C.c_ubyte * length)() if length else None
    if data is not None:
        if len(data) != length: raise ValueError('Wrong payload length')
        buf[:] = data
    count = U32()
    hr = invoke(ks, 3, (P,U32,P,U32,P), C.byref(req), C.sizeof(req), C.byref(buf) if buf is not None else None, length, C.byref(count))
    log.info('KS node=%d guid=%s id=0x%02X flags=0x%X size=%d HRESULT=0x%08X returned=%d', node,guid_text(guid),selector,flags,length,hr & 0xffffffff,count.value)
    return hr, count.value, bytes(buf) if buf is not None else b''

def prop(ks, node, selector, length, data=None):
    hr, count, raw = request(ks,node,XU2,selector,2 if data is not None else 1,length,data)
    check(hr, f'XU2 node={node} selector=0x{selector:02X} '+('SET' if data is not None else 'GET'))
    if data is None and count != length:
        raise RuntimeError(f'Unexpected GET size {count}; expected {length}')
    return raw

def property_size(ks, node, guid, selector):
    hr, size, _ = request(ks,node,guid,selector,1,0)
    if (hr & 0xffffffff) not in (0,0x800700EA,0x8007007A) or not 1 <= size <= 4096:
        raise RuntimeError(f'GET size unavailable: selector 0x{selector:02X}, HRESULT 0x{hr & 0xffffffff:08X}, size {size}')
    return size

def support(ks,node,guid,selector):
    hr,n,raw=request(ks,node,guid,selector,0x200,4)
    check(hr,'BASICSUPPORT')
    if n != 4: raise RuntimeError('Unexpected BASICSUPPORT size')
    return int.from_bytes(raw,'little')

def read_sized(ks,node,guid,selector):
    size=property_size(ks,node,guid,selector)
    hr,n,raw=request(ks,node,guid,selector,1,size)
    check(hr,f'GET selector 0x{selector:02X}')
    if n != size: raise RuntimeError(f'Unexpected GET size {n}; expected {size}')
    log.info('Read node=%d GUID=%s selector=0x%02X raw=%s',node,guid_text(guid),selector,raw.hex(' '))
    return raw

def descriptor(ks,node,guid):
    hr, size, _ = request(ks,node,guid,0,1,0)
    if (hr & 0xffffffff) not in (0,0x800700EA,0x8007007A) or not 18 <= size <= 1024:
        size = 256
    hr,count,raw = request(ks,node,guid,0,1,size)
    check(hr,'XU descriptor')
    if not 18 <= count <= size: raise RuntimeError(f'Invalid XU descriptor length: {count}')
    raw=raw[:count]
    if raw[:16] != bytes(guid): raise RuntimeError('Descriptor GUID does not match request')
    log.info('XU descriptor node=%d guid=%s controls=%d pins=%d raw=%s',node,guid_text(guid),raw[16],raw[17],raw.hex(' '))
    return raw

def node_control(topo,node):
    unknown, ks = P(), P()
    try:
        hr = invoke(topo,10,(U32,P,PP),node,C.byref(IID_UNKNOWN),C.byref(unknown))
        log.info('Node %d CreateNodeInstance(IUnknown) HRESULT=0x%08X',node,hr & 0xffffffff)
        check(hr,'CreateNodeInstance(IUnknown)')
        ks=query(unknown,IID_KS)
        log.info('Node %d QueryInterface(IKsControl) OK',node)
        return ks
    except OSError as exc:
        log.info('Node %d IUnknown route: %s; trying direct IKsControl',node,exc)
        release(ks); ks=P()
        hr=invoke(topo,10,(U32,P,PP),node,C.byref(IID_KS),C.byref(ks))
        if hr < 0:
            release(ks); check(hr,'CreateNodeInstance(IKsControl)')
        return ks
    finally:
        release(unknown)

@contextlib.contextmanager
def control(mon, ctx):
    filt, topo = P(), P()
    matches = {"func": [], "privacy": []}
    try:
        check(invoke(mon, 8, (P,P,P,PP), ctx, None, C.byref(IID_FILTER), C.byref(filt)), 'BindToObject')
        topo = query(filt, IID_TOPO)
        count = U32()
        check(invoke(topo, 8, (P,), C.byref(count)), 'get_NumNodes')
        log.info('Topology nodes: %s', count.value)
        if count.value > 128: raise RuntimeError('Unexpected node count')
        for node in range(count.value):
            ks = P(); keep = False
            try:
                ks=node_control(topo,node)
                for guid,selectors in ((XU1,(0x1B,)),(XU2,(0x08,PRIVACY_SELECTOR))):
                    try: descriptor(ks,node,guid)
                    except (OSError,RuntimeError): continue
                    for selector in selectors:
                        try:
                            access=support(ks,node,guid,selector)
                            log.info('Node %d selector 0x%02X support=0x%X',node,selector,access)
                            if not access & 1: continue
                            raw=read_sized(ks,node,guid,selector)
                            if bytes(guid)==bytes(XU2) and selector==PRIVACY_SELECTOR:
                                matches['privacy'].append((ks,node,raw,access)); keep=True
                            if bytes(guid)==bytes(XU1) and selector==FUNC_SELECTOR:
                                matches['func'].append((ks,node,raw,access)); keep=True
                        except (OSError,RuntimeError) as exc:
                            log.info('Node %d selector 0x%02X: %s',node,selector,exc)
            except (OSError,RuntimeError) as exc: log.info('Node %d: %s',node,exc)
            finally:
                if not keep: release(ks)
        if any(len(v)!=1 for v in matches.values()):
            raise RuntimeError('Could not uniquely identify XU1/0x1B and XU2/0x0F; write blocked.')
        yield matches['func'][0], matches['privacy'][0], filt
    finally:
        released=set()
        for records in matches.values():
            for ks,_,_,_ in records:
                if ks.value not in released:
                    release(ks); released.add(ks.value)
        release(topo); release(filt)

def scan():
    with com() as ole, monikers(ole) as entries:
        return [dict(cam) for cam,_,_ in entries]

def operation(path, desired=None):
    with com() as ole, monikers(ole) as entries:
        selected = [(cam,mon,ctx) for cam,mon,ctx in entries if cam['path'].casefold()==path.casefold()]
        if len(selected)!=1: raise RuntimeError('Camera not found or device identifier is ambiguous')
        cam,mon,ctx=selected[0]
        if cam['pid'] not in SUPPORTED: raise RuntimeError('Protocol has not been verified for this model')
        with control(mon,ctx) as ((ks1,node1,raw1,access1),(ks2,node2,raw2,access2),filt):
            if len(raw1)!=2 or len(raw2)!=2 or access2 & 3 != 3:
                raise RuntimeError('XU format or access has not been verified; write blocked.')
            if desired is None: return snapshot(ks1,node1,ks2,node2,filt), ''
            log.info('CAMERA ACTION requested=%s before XU1=%s XU2=%s',desired,raw1.hex(' '),raw2.hex(' '))
            send_property(ks2,node2,XU2,PRIVACY_SELECTOR,privacy_payload(desired))
            result=None
            for delay in (.10,.20,.30,.45,.50,.70):
                time.sleep(delay)
                result=snapshot(ks1,node1,ks2,node2,filt)
                log.info('ACTION readback=%r',result)
                if result.get('privacy_enabled') is desired:
                    break
            result.update(sent=desired)
            return result, ''


def set_microphone_privacy_bit(path, privacy):
    if type(privacy) is not bool: raise ValueError('Expected boolean microphone privacy')
    with com() as ole, monikers(ole) as entries:
        selected=[(cam,mon,ctx) for cam,mon,ctx in entries if cam['path'].casefold()==path.casefold()]
        if len(selected)!=1: raise RuntimeError('Camera not found or device identifier is ambiguous')
        cam,mon,ctx=selected[0]
        if cam['pid'] not in SUPPORTED: raise RuntimeError('This model does not support XU1 control')
        with control(mon,ctx) as ((ks1,node1,raw1,access1),_,filt):
            if len(raw1)!=2 or access1 & 3 != 3:
                raise RuntimeError('XU1/0x1B does not support both read and write access')
            current=read_sized(ks1,node1,XU1,FUNC_SELECTOR)
            payload=updated_mask(current,privacy)
            if payload!=current:
                send_property(ks1,node1,XU1,FUNC_SELECTOR,payload)
            for delay in (0,.15,.35):
                if delay: time.sleep(delay)
                actual=bool(func_mask(read_sized(ks1,node1,XU1,FUNC_SELECTOR)) & PRIVACY_BIT)
                if actual==privacy:
                    log.info('Microphone XU1 bit11 confirmed: %s',actual)
                    return actual
            raise RuntimeError('Camera did not confirm XU1 / bit 11')
