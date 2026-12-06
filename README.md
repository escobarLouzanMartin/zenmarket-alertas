# zenmarket-alertas

Revisa Mercari cada ~5 minutos con GitHub Actions y pasa los resultados al Worker de Cloudflare,
que filtra las publicaciones, recuerda las ya vistas y avisa por Telegram.

Secrets del repo (Settings → Secrets and variables → Actions):

- `WORKER_URL`: `https://zenmarket-alertas.martin-zenbot.workers.dev`
- `INGEST_KEY`: la clave compartida con el Worker

Las búsquedas y los filtros se configuran en el Worker (`WATCHES`), no acá.
