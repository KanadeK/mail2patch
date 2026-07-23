# Docker demo

Build the Python distribution first, then build and start the local-only API:

```bash
python -m build
docker compose -f docker/compose.yml up --build
```

Open `http://127.0.0.1:8765/docs`. The image runs as an unprivileged user,
mounts writable state at `/data`, and includes the synthetic `.eml` samples at
`/opt/mail2patch/examples/mail`.

The release asset keeps the same directory layout. Extract it, then run the
same `docker compose` command from the extracted root.

No credentials or customer data are included. The container does not add
authentication; keep the port bound to loopback unless an authenticated reverse
proxy is in front of it.

