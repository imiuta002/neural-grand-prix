from assets import *
import plistlib
contents=APP/'Contents'
meta={
 'CFBundleExecutable':'GrandPrix',
 'CFBundleIconFile':'GrandPrix.icns',
 'CFBundleIdentifier':'studio.neuralgrandprix.trackside.offline',
 'CFBundleName':'AI 大奖赛',
 'CFBundleDisplayName':'AI 大奖赛 · 互动完整版',
 'CFBundleDevelopmentRegion':'zh_CN',
 'CFBundleLocalizations':['zh_CN','zh-Hans'],
 'CFBundlePackageType':'APPL',
 'CFBundleInfoDictionaryVersion':'6.0',
 'CFBundleShortVersionString':'2.1',
 'CFBundleVersion':'21',
 'LSMinimumSystemVersion':'14.0',
 'LSApplicationCategoryType':'public.app-category.entertainment',
 'NSHighResolutionCapable':True,
 'NSPrincipalClass':'NSApplication',
 'NSHumanReadableCopyright':'NEURAL GRAND PRIX  ·  赛道特别版  /  虚构无人方程式'
}
write(contents/'Info.plist',plistlib.dumps(meta))
iconroot=QC/'GrandPrix.iconset'
sp.run(['node',HERE/'icon.cjs',iconroot],check=True)
sp.run(['/usr/bin/iconutil','-c','icns',iconroot,'-o',contents/'Resources/GrandPrix.icns'],check=True)
exe=contents/'MacOS/GrandPrix'
exe.parent.mkdir(exist_ok=True,parents=True)
sp.run(['xcrun','swiftc','-swift-version','5','-target','arm64-apple-macos14.0','-O',HERE/'GrandPrix.swift','-o',exe],check=True)
for f in [BASE/'打开大奖赛.html']+[ASSETS/p for p in PAGES.values()]:
    assert f.stat().st_size>=61440,f
sp.run(['plutil','-lint',contents/'Info.plist'],check=True)
if '--unsigned' not in sys.argv:
    sp.run(['codesign','--force','--sign','-','--timestamp=none',APP],check=True)
    sp.run(['codesign','--verify','--deep','--strict','--verbose=2',APP],check=True)
print('BUNDLE',APP,int(sum(p.stat().st_size for p in APP.rglob('*')if p.is_file())),'bytes')
