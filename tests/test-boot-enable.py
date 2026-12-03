#!/usr/bin/python3
"""Exercise systemd's offline enablement with the appliance drop-in."""
import subprocess
import tempfile
from pathlib import Path

source = Path(__file__).resolve().parents[1]
dropin = source / 'overlay/etc/systemd/system/jenkins.service.d/limits.conf'
assert dropin.read_text() == '[Service]\nLimitNOFILE=8192\n'
main = (source / 'conf.d/main').read_text()
assert 'systemctl enable jenkins.service' in main
assert "sed -i 's/^#\\(LimitNOFILE\\)/\\1/'" not in main
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    units = root / 'usr/lib/systemd/system'
    units.mkdir(parents=True)
    vendor = units / 'jenkins.service'
    text = '[Service]\nExecStart=/bin/true\n#LimitNOFILE=8192\n[Install]\nWantedBy=multi-user.target\n'
    vendor.write_text(text)
    target = root / 'etc/systemd/system/jenkins.service.d'
    target.mkdir(parents=True)
    (target / 'limits.conf').write_bytes(dropin.read_bytes())
    subprocess.run(['systemctl', '--root', str(root), 'enable', 'jenkins.service'], check=True, capture_output=True)
    link = root / 'etc/systemd/system/multi-user.target.wants/jenkins.service'
    assert link.is_symlink() and vendor.read_text() == text
    subprocess.run(['systemctl', '--root', str(root), 'is-enabled', 'jenkins.service'], check=True, capture_output=True)
print('offline Jenkins enablement fixture passed')
