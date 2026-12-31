# Local demonstration API

Use a Linux host with Python 3.13 or later, the project dependencies and a private account. By default only POST /v1/real is available. Leave WORKSHOP_EXTRA_ROUTES unset or set it to 0 for public use. The server skips the manual index even when WORKSHOP_PRIVATE_ROOT is present. Requests for /v1/pages and /v1/fictional return 404 before visitor identification or quota accounting. The CLI returns the same rejection and exits with code 2.

For a private session only, set WORKSHOP_EXTRA_ROUTES=1 before starting the server to enable both additional routes. Other values keep them off. Restart to change this setting. The CLI reads it on each invocation. For page search set WORKSHOP_PRIVATE_ROOT to the absolute owner-only directory containing .workshop-private outside the checkout, shared folders and public content. Never copy the manual or index into the site. When enabled without a usable index, page search returns HTTP 503.

Run scripts/workshop-api from the checkout in the foreground. Use scripts/workshop-api-stop from the same checkout, account and Python environment to stop only this instance. Both commands must see the same WORKSHOP_STATE directory. The default is ~/.local/share/workshop-api. Use a dedicated 0700 directory outside the checkout. The stop command verifies the process lock, executable, script, user, start time and arguments, then signals that process by Linux pidfd.

The listener is fixed to 127.0.0.1 on port 41761. One worker has a 256 MiB address-space ceiling, two admitted requests, no work queue and a two-second application budget including reading the body. The HTTP server also bounds transport concurrency. Its own transport limits can reject a connection before the application receives a request. The application disables access logs. Never log bodies, request targets or query strings at an upstream proxy.

WORKSHOP_MODE defaults to local. Use it only for direct local requests. It ignores all identity headers. For a private operator-controlled reverse proxy, set WORKSHOP_MODE to proxy only after isolating access to the loopback listener. The proxy must discard incoming X-Workshop-Client-IP values and set one fresh address from the actual client connection. No untrusted local process may reach that listener. Missing, duplicate or malformed identity fails closed. X-Forwarded-For is ignored. Test this boundary before opening a link. The package makes no reverse proxy changes.

The daily limit is 40 attempts per IPv4 address or IPv6 /64 and 400 in total across routes. Shared networks can share a limit. Network changes can change the key. The server stores counters using hashed keys and rolls over at midnight in São Paulo. CLI calls use their own local counter file. Run local CLI invocations one at a time.

Use python3 -I -B scripts/workshop_request.py with one UTF-8 JSON object on standard input. Send route and body only. The wrapper limit is 4096 bytes. The JSON value of body may use 2048 bytes, including spaces inside braces. The command prints one public JSON body. Exit codes are 0 for HTTP 200 including refusals, 2 for 4xx and 3 for 5xx.

The request timer covers the quota write. Two separate locks protect capacity and accounting. A slow disk cannot block the HTTP event loop. A timed-out write retains its slot until completion and can still count once. A visitor who has spent 40 attempts cannot debit the shared balance. The overall limit takes precedence when both quotas are exhausted. Rejections for unavailable identity or capacity do not spend credits.

A missing quota file starts an empty counter. Invalid UTF-8, duplicate keys, inconsistent totals, an unsafe file or failed persistence stop admission with 503 source_unavailable. The worker retries on the next São Paulo day. For same-day recovery restore a verified current-day counter with the process stopped, then restart. Keep the directory private and the files at mode 0600. Never reset a live counter by removing a file. The process uses a single local filesystem and Linux flock, /proc and pidfd. The stop command matches the kernel lock owner and inode. It reports success only after observing process exit within five seconds. Failure does not trigger a stronger signal.

## Local checks

With the project environment active, run `ruff check .`, `mypy` and `python -m pytest --strict-markers tests evals/test_grading.py`. Database tests need the disposable CI database. Storage tests use temporary counters. Verify the proxy and shutdown before deployment.

For a separate offline wording check, run `python -I -B scripts/check_card_wording.py /absolute/private/transcript.md`. The file must be outside this repository. Use one fenced text block per source page or separate plain-text pages with form feeds. Exit 1 reports matching eight-word windows by card and field. Exit 2 signals an invalid input. Keep transcripts out of the package and tests.
