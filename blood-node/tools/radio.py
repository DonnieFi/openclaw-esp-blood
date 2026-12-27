"""Install from the official, digest-verified esp-wifi-sys-esp32c6 crate.
No fallback to a partial or failed mirror fetch. Never edits third-party verifiers.
"""
import hashlib, io, json, sys, tarfile
from pathlib import Path
src,dest=map(Path,sys.argv[1:])
name="esp-wifi-sys-esp32c6-0.4.0/"
# Published registry checksum: https://index.crates.io/es/p-/esp-wifi-sys-esp32c6
digest="5d0068bc08ae8d5d9240d6559e626608b93bf23244ae39a7eb974dbde9f2320c"
data=src.read_bytes()
if hashlib.sha256(data).hexdigest()!=digest:raise SystemExit('unexpected crate')
libs="coexist core espnow mesh net80211 phy pp printf regulatory smartconfig wapi wpa_supplicant".split()
objects={}
with tarfile.open(fileobj=io.BytesIO(data)) as t:
    assert json.load(t.extractfile(name+'.cargo_vcs_info.json'))['git']['sha1']=='5bd8857ccc0e385629aaff0e60d447a594ecfa0c'
    for n in libs:
        fname='lib'+n+'.a'
        a=t.extractfile(name+'libs/'+fname).read()
        if not a.startswith(b'!<arch>\n'):raise SystemExit('archive header missing')
        if n=='phy' and hashlib.sha256(a).hexdigest()!='5ebda577864f5e90a34d90317360a5957d6c5ba133446461d697d65297caf04e':raise SystemExit('unexpected PHY archive')
        objects[fname]=a
dest.mkdir(exist_ok=True)
for f,b in objects.items():
    if (dest/f).exists() and (dest/f).read_bytes()!=b:raise SystemExit('existing object mismatch')
    if not (dest/f).exists():(dest/f).write_bytes(b)
    print(hashlib.sha256(b).hexdigest()+'  '+f)

