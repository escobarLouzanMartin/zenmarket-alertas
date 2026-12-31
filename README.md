# zenmarket-alertas

Revisa Mercari varias veces por día con GitHub Actions (cada corrida programada hace 4 revisiones, una cada 15 minutos) y pasa los resultados al Worker de Cloudflare,
que filtra las publicaciones, recuerda las ya vistas y avisa por Telegram.

Secrets del repo (Settings → Secrets and variables → Actions):

- `WORKER_URL`: `https://zenmarket-alertas.martin-zenbot.workers.dev`
- `INGEST_KEY`: la clave compartida con el Worker

Las búsquedas y los filtros se configuran en el Worker (`WATCHES`), no acá.
