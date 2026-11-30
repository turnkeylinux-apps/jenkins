import importlib.util
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    'jenkins_url', Path(__file__).resolve().parents[1] /
    'overlay/usr/lib/inithooks/bin/jenkins_url.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class JenkinsUrlTests(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(module.site_url('server.example.test'),
                         'https://server.example.test/')
        self.assertEqual(module.site_url('http://192.0.2.3:8080/'),
                         'http://192.0.2.3:8080/')
        self.assertEqual(module.site_url(''), '')
        for value in ('https://user@host/', 'host/path', 'host?x=1', 'host?', 'host#',
                      'host:99999', 'host name'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                module.site_url(value)

    def test_preserves_other_settings_and_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            config.write_text('<location><jenkinsUrl>http://localhost:8080/</jenkinsUrl>'
                              '<adminAddress>owner@example.test</adminAddress></location>')
            with patch.object(module, 'CONFIG', config), \
                    patch.object(module.subprocess, 'run', return_value=SimpleNamespace(stdout='active\n')) as service:
                module.set_url('https://server.example.test/')
                self.assertEqual(module.current_url(), 'https://server.example.test/')
                self.assertIn('<adminAddress>owner@example.test</adminAddress>',
                              config.read_text())
                self.assertEqual([call.args[0][1] for call in service.call_args_list],
                                 ['show', 'stop', 'start'])

    def test_stopped_service_stays_stopped(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            config.write_text('<location><jenkinsUrl>http://localhost:8080/</jenkinsUrl></location>')
            with patch.object(module, 'CONFIG', config), patch.object(
                    module.subprocess, 'run', return_value=SimpleNamespace(stdout='inactive\n')) as service:
                module.set_url('https://server.example.test/')
                self.assertEqual(service.call_count, 1)

    def test_starting_service_is_stopped_and_restored(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            config.write_text('<location><jenkinsUrl>http://localhost:8080/</jenkinsUrl></location>')
            with patch.object(module, 'CONFIG', config), patch.object(
                    module.subprocess, 'run', return_value=SimpleNamespace(stdout='activating\n')) as service:
                module.set_url('https://server.example.test/')
                self.assertEqual([call.args[0][1] for call in service.call_args_list],
                                 ['show', 'stop', 'start'])

    def test_missing_url_can_be_configured_without_losing_other_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            original = '<location><adminAddress>owner@example.test</adminAddress></location>'
            config.write_text(original)
            with patch.object(module, 'CONFIG', config), patch.object(
                    module.subprocess, 'run', return_value=SimpleNamespace(stdout='active\n')) as service:
                module.set_url('https://server.example.test/')
                self.assertEqual(module.current_url(), 'https://server.example.test/')
                self.assertIn('<adminAddress>owner@example.test</adminAddress>',
                              config.read_text())
                self.assertEqual([call.args[0][1] for call in service.call_args_list],
                                 ['show', 'stop', 'start'])

    def test_self_closing_root_can_be_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            config.write_text("<?xml version='1.1' encoding='UTF-8'?>\n"
                              '<jenkins.model.JenkinsLocationConfiguration/>')
            with patch.object(module, 'CONFIG', config), patch.object(
                    module.subprocess, 'run', return_value=SimpleNamespace(stdout='inactive\n')):
                module.set_url('https://server.example.test/')
                self.assertEqual(module.current_url(), 'https://server.example.test/')

    def test_self_closing_url_can_be_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            config.write_text('<location><jenkinsUrl/><adminAddress>owner@example.test'
                              '</adminAddress></location>')
            with patch.object(module, 'CONFIG', config), patch.object(
                    module.subprocess, 'run', return_value=SimpleNamespace(stdout='inactive\n')):
                module.set_url('https://server.example.test/')
                self.assertEqual(module.current_url(), 'https://server.example.test/')
                self.assertIn('<adminAddress>owner@example.test</adminAddress>',
                              config.read_text())

    def test_duplicate_urls_are_not_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'location.xml'
            original = '<location><jenkinsUrl/><jenkinsUrl/></location>'
            config.write_text(original)
            with patch.object(module, 'CONFIG', config), patch.object(
                    module.subprocess, 'run', return_value=SimpleNamespace(stdout='inactive\n')):
                with self.assertRaises(RuntimeError):
                    module.set_url('https://server.example.test/')
                self.assertEqual(config.read_text(), original)


if __name__ == '__main__':
    unittest.main()
