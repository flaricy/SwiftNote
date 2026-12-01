#!/usr/bin/env python3
"""Offline compiler-only fallback; does not change Xcode setup or licenses."""
import os, pathlib, plistlib, re, shutil, subprocess, sys, tempfile, hashlib, platform
root = pathlib.Path(__file__).resolve().parents[1]
work = root/'build'/'CLT'
work.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, DEVELOPER_DIR='/Library/Developer/CommandLineTools')
swiftc='/Library/Developer/CommandLineTools/usr/bin/swiftc'
arch=os.environ.get('ARCH', platform.machine())
base=[swiftc,'-swift-version','5','-target',arch+'-apple-macosx14.0','-sdk','/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk']
mode=sys.argv[1] if len(sys.argv)>1 else 'release'
lib=work/'Library';lib.mkdir(exist_ok=True)
accessor=lib/'ResourceBundle.swift'
accessor.write_text('''import Foundation
extension Bundle {
    static let module: Bundle = {
        let name = "SwiftMath_SwiftMath.bundle"
        for root in [Bundle.main.resourceURL, Bundle.main.bundleURL, URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()] {
            if let root, let bundle = Bundle(url: root.appendingPathComponent(name)) { return bundle }
        }
        fatalError("Missing math resources")
    }()
}
''')
source=root/'Vendor/SwiftMath/Sources/SwiftMath'
archive=lib/'libSwiftMath.a'
sources = sorted(source.rglob('*.swift'))
stamp = lib/'cache-key'
key = hashlib.sha256((arch + str(pathlib.Path(swiftc).stat().st_mtime_ns)).encode() + accessor.read_bytes() + b''.join(p.read_bytes() for p in sources)).hexdigest()
if not archive.exists() or not stamp.exists() or stamp.read_text() != key:
    subprocess.run(base+['-O','-emit-library','-static','-emit-module','-module-name','SwiftMath','-emit-module-path',str(lib/'SwiftMath.swiftmodule'),'-o',str(archive)]+[str(p) for p in sources]+[str(accessor)],env=env,check=True)
    stamp.write_text(key)
resources=work/'SwiftMath_SwiftMath.bundle'
if not resources.exists():
    resources.mkdir()
    shutil.copytree(source/'mathFonts.bundle',resources/'mathFonts.bundle')
    (resources/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'org.swiftnote.math-resources','CFBundlePackageType':'BNDL'}))
common=['Model.swift','Editor.swift','MathFormula.swift','FormulaEditor.swift','Localization.swift','TextColors.swift']
files=([root/'Source'/n for n in common]+[root/'Tests/main.swift']) if mode=='test' else list((root/'Source').glob('*.swift'))
exe=work/('Regression' if mode=='test' else 'LocalNotes')
subprocess.run(base+(['-O'] if mode=='release' else ['-g','-D','DEBUG'])+['-I',str(lib),'-L',str(lib),'-lSwiftMath','-o',str(exe)]+[str(p) for p in files],env=env,check=True)
if mode=='test':
    with tempfile.TemporaryDirectory(prefix='swiftnote-regression-') as temp:
        subprocess.run([str(exe),temp],env=dict(env,LOCALNOTES_DATA_DIR=temp),check=True)
else:
    app=root/'build'/('Debug-随记.app' if mode=='debug' else '随记.app')
    if app.exists():shutil.rmtree(app)
    (app/'Contents/MacOS').mkdir(parents=True);(app/'Contents/Resources').mkdir()
    shutil.copy2(exe,app/'Contents/MacOS/LocalNotes')
    shutil.copy2(root/'Assets/AppIcon.icns',app/'Contents/Resources/AppIcon.icns')
    shutil.copytree(resources,app/'Contents/Resources'/resources.name)
    info=plistlib.loads((root/'Config/Mac-Info.plist').read_bytes());project=(root/'project.yml').read_text()
    info.update(CFBundleDevelopmentRegion='en',CFBundleExecutable='LocalNotes',CFBundleIdentifier='io.github.flaricy.SwiftNote',CFBundlePackageType='APPL',LSMinimumSystemVersion='14.0',CFBundleShortVersionString=re.search(r"MARKETING_VERSION: '([^']+)'",project)[1],CFBundleVersion=re.search(r"CURRENT_PROJECT_VERSION: '([^']+)'",project)[1])
    (app/'Contents/Info.plist').write_bytes(plistlib.dumps(info))
    subprocess.run(['codesign','--force','--deep','--sign','-',str(app)],env=env,check=True)
    print(app)
