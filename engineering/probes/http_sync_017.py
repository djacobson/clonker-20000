"""Count lost-response GETs on loopback with blocking clients."""

from http.client import HTTPConnection
from socketserver import StreamRequestHandler, TCPServer
from threading import Thread

import urllib3


class Drop(StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(1)
        first = self.rfile.readline()
        while True:
            line = self.rfile.readline()
            if not line:
                return
            if line == b"\r\n":
                self.server.requests.append(first)
                return


def main():
    print(urllib3.__version__)
    with TCPServer(("127.0.0.1", 0), Drop) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            for mode in ("stdlib", "default", "disabled"):
                server.requests = []
                client = (HTTPConnection if mode == "stdlib" else urllib3.HTTPConnectionPool)(
                    *server.server_address, timeout=1)
                try:
                    if mode == "stdlib":
                        client.request("GET", "/act")
                        client.getresponse()
                    else:
                        options = {"retries": False} if mode == "disabled" else {}
                        client.urlopen("GET", "/act", redirect=False, **options)
                except (OSError, urllib3.exceptions.HTTPError) as error:
                    print(mode, type(error).__name__, server.requests)
                finally:
                    client.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
