import argparse
import contextlib
import ctypes as C
import json
import logging
import os
from pathlib import Path
import sys
import time
import uvc
from config_store import Store

BASE = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
VERSION = '1.0.5'

@contextlib.contextmanager
def mutex(timeout=15000):
    if os.name != 'nt':
        yield
        return
    k = C.WinDLL('kernel32', use_last_error=True)
    k.CreateMutexW.argtypes = [C.c_void_p, C.c_int, C.c_wchar_p]
    k.CreateMutexW.restype = C.c_void_p
    k.WaitForSingleObject.argtypes = [C.c_void_p, C.c_uint32]
    k.WaitForSingleObject.restype = C.c_uint32
    k.ReleaseMutex.argtypes = [C.c_void_p]; k.ReleaseMutex.restype = C.c_int
    k.CloseHandle.argtypes = [C.c_void_p]; k.CloseHandle.restype = C.c_int
    h = k.CreateMutexW(None, False, 'Local\\Insta360PrivacyMode.Operation')
    if not h: raise C.WinError(C.get_last_error())
    acquired = False
    try:
        result = k.WaitForSingleObject(h, timeout)
        if result not in (0, 0x80): raise RuntimeError('Camera operation is busy or mutex wait failed.')
        acquired = True
        yield
    finally:
        if acquired: k.ReleaseMutex(h)
        k.CloseHandle(h)

class CLIError(Exception):
    def __init__(self, message, code=1, **details):
        super().__init__(message); self.code = code; self.details = details

def choose(cameras, selector):
    candidates = [c for c in cameras if c['pid'] in uvc.SUPPORTED]
    if selector:
        key = selector.strip().casefold()
        candidates = [c for c in candidates if key in (c['pid'].casefold(), c['instance'].casefold(), c['path'].casefold())]
    if len(candidates) != 1:
        raise CLIError('No unique supported camera. Use --list and specify exact --camera InstanceID.', 2, matches=len(candidates))
    return candidates[0]

def execute(action, selector=None, base=BASE):
    store = Store(base/'config.ini')
    if action == 'preferences':
        return {'ok':True,'action':action,'disable_mic':store.disable_mic()}
    if action in ('mic-config-on','mic-config-off'):
        enabled = action == 'mic-config-on'
        store.set_disable_mic(enabled)
        result = {'ok':True,'action':action,'disable_mic':enabled,'applied':False}
        try:
            cameras = uvc.scan()
            cam = choose(cameras, selector if selector is not None else store.cfg['Settings'].get('Camera',''))
            result['applied'] = uvc.set_microphone_privacy_bit(cam['path'], enabled) is enabled
            if not result['applied']: result['warning'] = 'Saved; camera did not confirm microphone setting.'
        except Exception as exc:
            result['warning'] = 'Saved; camera update failed: '+str(exc)
        return result
    cameras = uvc.scan()
    store.sync(cameras)
    if action == 'list':
        return {'ok': True, 'action': action, 'cameras': [dict(c, supported=c['pid'] in uvc.SUPPORTED) for c in cameras]}
    cam = choose(cameras, selector if selector is not None else store.cfg['Settings'].get('Camera',''))
    path = cam['path']
    def read():
        state, _ = uvc.operation(path, None)
        return state
    if action in ('mic-on', 'mic-off'):
        desired_mic = action == 'mic-on'
        if uvc.set_microphone_privacy_bit(path, desired_mic) is not desired_mic:
            raise CLIError('Microphone privacy setting not confirmed.', 4, camera=cam)
        state = read()
        if state.get('bit11') is not desired_mic:
            raise CLIError('Microphone privacy readback differs from requested setting.', 4, camera=cam)
        store.set_disable_mic(desired_mic)
        return {'ok':True,'action':action,'camera':cam,'privacy_enabled':state.get('privacy_enabled'),
                'mic_in_privacy':desired_mic,'confirmed':True,'source':state.get('privacy_source')}
    if action in ('toggle', 'status'):
        state = read()
        actual = state.get('privacy_enabled')
        if type(actual) is not bool and (action != 'status' or type(state.get('bit11')) is not bool):
            raise CLIError('Actual privacy state is unavailable; no toggle command sent.', 3, camera=cam, privacy_enabled=None)
        if action == 'status':
            return {'ok':True,'action':action,'camera':cam,'privacy_enabled':actual,'mic_in_privacy':state.get('bit11'),'source':state.get('privacy_source')}
        desired = not actual
    else:
        desired = action == 'on'
    if desired:
        try:
            wanted_mic=store.disable_mic()
        except ValueError as exc:
            raise CLIError('Invalid DisableMic in config.ini; use true or false.', 2) from exc
        try:
            if uvc.set_microphone_privacy_bit(path,wanted_mic) is not wanted_mic:
                raise RuntimeError('Microphone privacy setting not confirmed.')
        except Exception as exc:
            raise CLIError('Cannot apply DisableMic: '+str(exc),4,camera=cam) from exc
    state, _ = uvc.operation(path, desired)
    actual = state.get('privacy_enabled')
    if actual is not desired:
        for _ in range(4):
            time.sleep(.5)
            state = read(); actual = state.get('privacy_enabled')
            if actual is desired: break
    if actual is not desired:
        raise CLIError('Privacy command sent, but device did not confirm requested state.', 4, camera=cam,
                       requested_privacy=desired, privacy_enabled=actual if type(actual) is bool else None,
                       source=state.get('privacy_source'))
    return {'ok':True,'action':action,'camera':cam,'requested_privacy':desired,'privacy_enabled':actual,
            'confirmed':True,'mic_in_privacy':state.get('bit11'),'source':state.get('privacy_source')}

def write_result(base, result):
    path = base/'cli_result.json'
    tmp = base/f'cli_result.{os.getpid()}.tmp'
    text = json.dumps(result, ensure_ascii=False, indent=2)+'\n'
    try:
        tmp.write_text(text, encoding='utf-8'); tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    if sys.stdout is not None:
        try: print(text, end='')
        except UnicodeError: print(json.dumps(result, ensure_ascii=True))

def main(argv=None):
    p = argparse.ArgumentParser(description='Insta360 Link 2 direct UVC privacy CLI')
    g = p.add_mutually_exclusive_group()
    for flag in ('toggle','on','off','status','list','mic-on','mic-off','preferences','mic-config-on','mic-config-off'): g.add_argument('--'+flag,action='store_true')
    p.add_argument('--camera', help='Exact PID, InstanceID or DevicePath; overrides config.ini')
    p.add_argument('--version', action='version', version=VERSION)
    a = p.parse_args(argv)
    action = next((x for x in ('toggle','on','off','status','list','mic-on','mic-off','preferences','mic-config-on','mic-config-off') if getattr(a,x.replace('-','_'))), 'toggle')
    try:
        logging.basicConfig(filename=BASE/'privacy_cli.log',level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',encoding='utf-8')
        with mutex():
            try:
                result = execute(action,a.camera,BASE); code=0
            except CLIError as exc:
                code=exc.code; result={'ok':False,'action':action,'error':str(exc),**exc.details}; logging.warning('%s',exc)
            except Exception as exc:
                code=1; result={'ok':False,'action':action,'error':str(exc)}; logging.exception('Camera operation failed')
            result['exit_code']=code
            write_result(BASE,result)
            return code
    except Exception as exc:
        logging.exception('CLI initialization/result failure')
        if sys.stderr is not None: print(str(exc),file=sys.stderr)
        return 1

if __name__=='__main__': sys.exit(main())
