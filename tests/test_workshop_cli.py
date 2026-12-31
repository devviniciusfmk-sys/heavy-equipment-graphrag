"""Transport tests with no service, counter or private index."""

import json
import runpy
import unittest
from pathlib import Path

CLI = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "workshop_request.py"))


class CliEnvelope(unittest.TestCase):
    def test_body_bytes_and_public_projection(self) -> None:
        for route in CLI["ROUTES"]:
            for raw in (
                b'{"question": "abc","question": 0}',
                b'{"question":"\\u00e7"}',
                b'{"serial": 1.0}',
                b"[]",
                b"null",
                b'{"question":"x"}',
            ):
                seen: list[tuple[str, bytes]] = []

                def invoke(
                    path: str, data: bytes, captured: list[tuple[str, bytes]] = seen
                ) -> tuple[int, dict[str, str]]:
                    captured.append((path, data))
                    return 503, {"status": "rejected", "reason": "source_unavailable"}

                inp = b' { "body": ' + raw + b', "route": ' + json.dumps(route).encode() + b" }\n"
                status, result = CLI["handle"](inp, invoke)
                self.assertEqual(seen, [(route, raw)])
                self.assertEqual(status, 503)
                self.assertEqual(result, {"status": "rejected", "reason": "source_unavailable"})

    def test_invalid_envelopes(self) -> None:
        for data in [
            b"",
            b"{}",
            b"[]",
            b"\xff",
            b"x" * 4097,
            b'{"route":"/v1/pages?probe","body":{}}',
            b'{"route":"/v1/pages","route":"probe","body":{}}',
            b'{"route":"/v1/real","body":{},"extra":"probe"}',
            b'{"route":"/v1/real","body":{}} probe',
            b'{"route":"/v1/real","body":' + b"[" * 1300 + b"]" * 1299 + b"}",
        ]:
            code, out = CLI["handle"](data, lambda *_: self.fail("unexpected invocation"))
            self.assertEqual(code, 400)
            self.assertEqual(
                out, {"status": "rejected", "field": "body", "reason": "invalid_request"}
            )
            self.assertNotIn("probe", json.dumps(out))

    def test_wrapper_cap(self) -> None:
        raw = b'{"route":"/v1/real", "body":  { }   }'.ljust(4096)
        self.assertEqual(CLI["envelope"](raw), ("/v1/real", b"{ }"))
        with self.assertRaises(ValueError):
            CLI["envelope"](raw + b" ")

    def test_transport_keeps_byte_boundaries(self) -> None:
        for size in (2047, 2048, 2049):
            body = b"{" + b" " * (size - 2) + b"}"
            raw = b'{"route":"/v1/pages","body":' + body + b"}"
            self.assertEqual(CLI["envelope"](raw), ("/v1/pages", body))


if __name__ == "__main__":
    unittest.main()
