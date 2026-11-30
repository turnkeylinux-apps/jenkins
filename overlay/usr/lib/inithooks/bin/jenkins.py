#!/usr/bin/python3
"""Configure the Jenkins administrator and public address.

Option:
    --pass=     unless provided, will ask interactively
    --domain=   optional public hostname or HTTP(S) URL
"""

import getopt
import os
import subprocess
import sys

from libinithooks.dialog_wrapper import Dialog
from libinithooks import inithooks_cache
from jenkins_url import DEFAULT, current_url, set_url, site_url


def usage(s=None):
    if s:
        print("Error:", s, file=sys.stderr)
    print("Syntax: %s [options]" % sys.argv[0], file=sys.stderr)
    print(__doc__, file=sys.stderr)
    sys.exit(1)


def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "h", ['help', 'pass=', 'domain='])
    except getopt.GetoptError as e:
        usage(e)

    password = os.environ.pop("APP_PASS", "")
    domain = ''

    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()
        elif opt == '--pass':
            password = val
        elif opt == '--domain':
            domain = val

    configure_account = True
    prompt_site = bool(os.environ.get('_TURNKEY_INIT') and sys.stdin.isatty()
                       and (not domain or domain.upper() == 'DEFAULT'))
    if os.environ.get('_TURNKEY_RECONFIGURE'):
        d = Dialog('TurnKey Linux - Reconfigure')
        choice = d.menu('Jenkins settings', 'Choose the setting to change.',
                        [('account', 'Administrator password'),
                         ('address', 'Public Jenkins address')])
        configure_account = choice == 'account'
        password = ''
        domain = ''
        prompt_site = choice == 'address'

    if prompt_site:
        if 'd' not in locals():
            d = Dialog('TurnKey Linux - First boot configuration')
        existing = current_url()
        blank_hint = ('Leave blank to keep the current address.' if existing
                      else 'Leave blank to configure it later.')
        if existing == DEFAULT:
            existing = ''
        while True:
            _, value = d.inputbox('Jenkins address',
                'Enter the hostname or IP address users will use to reach '
                'Jenkins. Build links will use this address. Changing it '
                'restarts Jenkins and may interrupt running builds. ' +
                blank_hint, existing, 'Apply', '')
            try:
                domain = site_url(value)
                break
            except ValueError as exc:
                d.error(str(exc))
    else:
        try:
            domain = site_url(domain)
        except ValueError as exc:
            print('Invalid Jenkins address:', exc, file=sys.stderr)
            sys.exit(1)

    if domain:
        set_url(domain)
        inithooks_cache.write('APP_DOMAIN', domain)

    if not configure_account:
        return

    if not password:
        d = Dialog('TurnKey Linux - First boot configuration')
        password = d.get_password(
            "Jenkins Password",
            "Enter new password for the Jenkins 'admin' account.")

    subprocess.run(
        ["/usr/lib/inithooks/bin/jenkins_password.sh"],
        input=f"{password}\n",
        text=True,
        check=True,
    )

if __name__ == "__main__":
    main()
