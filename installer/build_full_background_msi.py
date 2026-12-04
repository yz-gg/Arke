"""Build the x64 MSI on Windows with CPython 3.10 or 3.11 and msilib."""
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

import msilib as m
from msilib import schema, sequence

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'downloads' / 'Arke-Full-Background-0.11.1-x64.msi'
EXE_SHA = 'f1244a5e0bb9b688c11a2e6cea8e1a72a25a9aa502f07ac5c5f776b8a76030b5'
NAME = 'Arke Full Background'
PRODUCT = '{EF44F0B8-42E9-49AE-A728-6D5BB13D24EF}'
COMPONENT = '{0FD2874B-BFCF-4608-A644-38004322D697}'


def build(exe, temp):
    if not m.Win64 or hashlib.sha256(exe.read_bytes()).hexdigest() != EXE_SHA:
        raise ValueError('Expected x64 Python and the verified full-background executable')
    payload = ('arke.exe', 'portable.txt', 'LICENSE', 'THIRD_PARTY_LICENSES.md')
    shutil.copyfile(exe, temp / payload[0]); (temp / payload[1]).write_text('Arke portable profile\n', encoding='ascii')
    for name in payload[2:]:
        shutil.copyfile(ROOT / name, temp / name)
    db = m.init_database('package.msi', schema, NAME, PRODUCT, '0.11.1', 'Arke community build')
    def rows(table, values):
        m.add_data(db, table, values)
    rows('Property', [('DefaultUIFont', 'Normal'), ('INSTALLLEVEL', '1'), ('SecureCustomProperties', 'INSTALLDIR')])
    rows('TextStyle', [('Normal','Segoe UI',9,None,0)])
    rows('Directory', [('TARGETDIR',None,'SourceDir'), ('LocalAppDataFolder','TARGETDIR','.'),
                       ('INSTALLDIR','LocalAppDataFolder','ARKEBG|Arke Full Background'), ('ProgramMenuFolder','TARGETDIR','.')])
    rows('Feature', [('Main',None,NAME,None,1,1,'INSTALLDIR',0)])
    rows('Component', [('Application',COMPONENT,'INSTALLDIR',256,None,'ArkeExe')])
    rows('FeatureComponents', [('Main','Application')])
    cab = m.CAB('payload')
    for filename, identifier, target in zip(payload, ('ArkeExe','Portable','License','Notices'),
            ('arke.exe','portable.txt','LICENSE','NOTICES.MD|THIRD_PARTY_LICENSES.md')):
        seq, _ = cab.append(str(temp / filename), filename, identifier)
        rows('File', [(identifier,'Application',target,(temp / filename).stat().st_size,None,None,512,seq)])
    rows('Shortcut', [('StartArke','ProgramMenuFolder','ARKEBG|Arke Full Background','Application','[#ArkeExe]',None,
                       'Arke with full-window wallpaper',None,None,None,1,'INSTALLDIR')])
    rows('InstallExecuteSequence', sequence.InstallExecuteSequence)
    rows('AdminExecuteSequence', sequence.AdminExecuteSequence)
    rows('AdminUISequence', [('CostInitialize',None,800),('FileCost',None,900),('CostFinalize',None,1000),('ExecuteAction',None,1300)])
    rows('InstallUISequence', [('CostInitialize',None,800),('FileCost',None,900),('CostFinalize',None,1000),
                               ('SetupFolder','NOT Installed',1100),('ExecuteAction',None,1300)])
    dlg = m.Dialog(db,'SetupFolder',50,50,345,115,3,'[ProductName] Setup','Location','Install','Cancel')
    dlg.text('Label',12,13,320,16,3,'Choose a writable folder for the application and its settings.')
    dlg.control('Location','PathEdit',12,37,321,18,3,'INSTALLDIR',None,'Install',None)
    install = dlg.pushbutton('Install',204,81,60,18,3,'Install','Cancel')
    install.event('SetTargetPath','INSTALLDIR', '1', 1)
    install.event('EndDialog','Return', '1', 2)
    dlg.pushbutton('Cancel',272,81,61,18,3,'Cancel','Location').event('EndDialog','Exit')
    cab.commit(db)
    db.Commit(); del dlg, install, db
    OUT.parent.mkdir(exist_ok=True)
    shutil.copyfile(temp / 'package.msi', OUT)


if __name__ == '__main__':
    executable = Path(sys.argv[1]).resolve()
    cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        try:
            os.chdir(folder)
            build(executable, Path(folder))
        finally:
            os.chdir(cwd)
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    OUT.with_suffix('.msi.sha256').write_text(f'{digest}  {OUT.name}\n', encoding='ascii')
    print(digest, OUT.name)
