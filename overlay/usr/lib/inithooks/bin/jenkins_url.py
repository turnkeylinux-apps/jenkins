"""Manage the Jenkins public URL while preserving its other settings."""

import ipaddress
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

CONFIG = Path('/var/lib/jenkins/jenkins.model.JenkinsLocationConfiguration.xml')
DEFAULT = 'http://localhost:8080/'


def site_url(value):
    value = value.strip()
    if not value or value.upper() == 'DEFAULT':
        return ''
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError('Enter an address without whitespace or control characters.')
    if '?' in value or '#' in value:
        raise ValueError('Enter an address without a query or fragment.')
    if not re.match(r'^https?://', value, re.IGNORECASE):
        value = 'https://' + value
    try:
        url = urlsplit(value)
        host, port = url.hostname, url.port
    except ValueError as exc:
        raise ValueError('Enter a valid hostname or IP address.') from exc
    if (url.scheme.lower() not in ('http', 'https') or not host or
            url.username is not None or url.password is not None or
            url.path not in ('', '/') or url.query or url.fragment or
            (port is not None and not 1 <= port <= 65535)):
        raise ValueError('Enter a hostname or IP address without a path.')
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if (len(host) > 253 or not all(re.fullmatch(
                r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', part)
                for part in host.rstrip('.').split('.'))):
            raise ValueError('Enter a valid hostname or IP address.')
    return value.rstrip('/') + '/'


def current_url():
    return ElementTree.parse(CONFIG).getroot().findtext('jenkinsUrl', default='')


def set_url(url):
    if current_url() == url:
        return
    # Jenkins owns this file in memory, so stop it before updating the file.
    state = subprocess.run(['systemctl', 'show', 'jenkins', '--property=ActiveState',
                            '--value'], check=True, text=True,
                           stdout=subprocess.PIPE).stdout.strip()
    if state not in ('active', 'activating', 'reloading', 'deactivating',
                     'inactive', 'failed'):
        raise RuntimeError('Unable to determine Jenkins service state')
    running = state in ('active', 'activating', 'reloading')
    if running or state == 'deactivating':
        subprocess.run(['systemctl', 'stop', 'jenkins'], check=True)
    try:
        original = CONFIG.read_text(encoding='utf-8')
        root = ElementTree.fromstring(original)
        if len(root.findall('jenkinsUrl')) > 1:
            raise RuntimeError('Jenkins URL setting is duplicated')
        element = '<jenkinsUrl>' + url + '</jenkinsUrl>'
        updated, count = re.subn(r'<jenkinsUrl\s*/>|<jenkinsUrl>.*?</jenkinsUrl>',
                                  lambda _: element, original,
                                  count=1, flags=re.DOTALL)
        if count == 0:
            closing = '</' + root.tag + '>'
            if original.rstrip().endswith('/>') and len(root) == 0:
                position = original.rfind('/>')
                updated = original[:position] + '>\n  ' + element + '\n' + closing + original[position + 2:]
            elif original.rstrip().endswith(closing):
                position = original.rfind(closing)
                updated = original[:position] + '  ' + element + '\n' + original[position:]
            else:
                raise RuntimeError('Jenkins location configuration has an unexpected format')
        updated_root = ElementTree.fromstring(updated)
        values = updated_root.findall('jenkinsUrl')
        if len(values) != 1 or (values[0].text or '') != url:
            raise RuntimeError('Jenkins URL setting could not be updated')
        metadata = CONFIG.stat()
        fd, temporary = tempfile.mkstemp(prefix='.jenkins-location-', dir=CONFIG.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                os.fchmod(stream.fileno(), metadata.st_mode & 0o7777)
                os.fchown(stream.fileno(), metadata.st_uid, metadata.st_gid)
                stream.write(updated)
            os.replace(temporary, CONFIG)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    finally:
        if running:
            subprocess.run(['systemctl', 'start', 'jenkins'], check=True)
