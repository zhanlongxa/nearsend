import unittest
from unittest.mock import patch

from launcher import bind_listener, check_homepage


class LauncherTests(unittest.TestCase):
    def test_skip_busy_port(self):
        with bind_listener("127.0.0.1", [0]) as busy:
            port = busy.getsockname()[1]
            with bind_listener("127.0.0.1", [port, 0]) as listener:
                self.assertNotEqual(listener.getsockname()[1], port)
            with self.assertRaises(RuntimeError):
                bind_listener("127.0.0.1", [port])

    @patch("launcher.HTTPConnection")
    def test_probe_only_checks_local_homepage(self, connection):
        client = connection.return_value
        client.getresponse.return_value.status = 200
        check_homepage(5002)
        connection.assert_called_once_with("127.0.0.1", 5002, timeout=10)
        client.request.assert_called_once_with("HEAD", "/")
        client.close.assert_called_once()
        client.getresponse.return_value.status = 503
        with self.assertRaises(RuntimeError):
            check_homepage(5002)
