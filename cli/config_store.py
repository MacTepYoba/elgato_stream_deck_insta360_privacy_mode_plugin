import configparser
from pathlib import Path

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.cfg = configparser.ConfigParser(interpolation=None)
        self.cfg.optionxform = str
        self.cfg.read(self.path, encoding='utf-8-sig')
        if not self.cfg.has_section('Settings'): self.cfg.add_section('Settings')
        settings=self.cfg['Settings']
        settings.setdefault('RefreshSeconds','3')
        disable_mic=settings.get('DisableMic','false')
        items=[(k,v) for k,v in settings.items() if k!='DisableMic']
        settings.clear()
        for k,v in items:
            settings[k]=v
            if k=='RefreshSeconds': settings['DisableMic']=disable_mic
    def disable_mic(self):
        return self.cfg['Settings'].getboolean('DisableMic')
    def set_disable_mic(self, enabled):
        if type(enabled) is not bool: raise ValueError('Expected boolean DisableMic')
        self.cfg['Settings']['DisableMic']='true' if enabled else 'false'
        self.save()
    def sections(self): return [s for s in self.cfg.sections() if s.startswith('Camera') and s[6:].isdigit()]
    def sync(self, cameras):
        for section in self.sections(): self.cfg[section]['Connected']='false'
        for cam in cameras:
            matching=[s for s in self.sections() if self.cfg[s].get('DevicePath','').casefold()==cam['path'].casefold()]
            if len(matching)>1: raise ValueError('Duplicate DevicePath in config.ini')
            if matching: section=matching[0]
            else:
                i=1
                while self.cfg.has_section(f'Camera{i}'): i+=1
                section=f'Camera{i}'; self.cfg.add_section(section)
            self.cfg[section].update(Name=cam['name'],PID=cam['pid'],HardwareID=cam['hardware'],InstanceID=cam['instance'],DevicePath=cam['path'],Connected='true')
            self.cfg[section].setdefault('SerialNumber','')
        for section in self.sections():
            if self.cfg[section].get('Connected') == 'false': self.cfg[section]['LastCommand']='unknown'
        self.save()
    def serial(self,path,serial):
        if not serial: return
        for s in self.sections():
            if self.cfg[s].get('DevicePath','').casefold()==path.casefold(): self.cfg[s]['SerialNumber']=serial
        self.save()
    def save(self):
        temp=self.path.with_suffix('.tmp')
        with temp.open('w',encoding='utf-8') as f: self.cfg.write(f)
        temp.replace(self.path)
