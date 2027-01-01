# VisionLedger

**In development · Solo datos sintéticos · Verificación local**

[Ver la demo local · 53 s](docs/demo.mp4) · [Subtítulos en español](docs/demo.es.vtt) · [English captions](docs/demo.en.vtt)

[English](README.md) · [Modelo](docs/model-card.md) · [Resultados](docs/evidence.md) · [Guía de entrevista](docs/study.md)

Un equipo de bodega necesita comprobar qué objeto cruzó una línea y en qué momento. VisionLedger genera escenas propias, clasifica la carga, construye una trayectoria por objeto y enlaza cada cruce a su clip y al fotograma original. Las decisiones humanas se registran por separado.

![Fotograma de referencia de una omisión](docs/images/miss.png)

## Recorrido técnico

![Del resultado al fotograma original](docs/decision.es.svg)

Sigue un evento con marca de tiempo hasta su fotograma y su clip. Después inspecciona las dos cajas superpuestas que el detector omitió. La medición se limita a estas escenas sintéticas.

[Pruebas y resultados](docs/evidence.md) · [Guía de estudio](docs/study.md) · [Asistencia de IA](docs/AI-ASSISTANCE.md)

## Instalación

Usa Python 3.12 con uv, Node 24.22.3, npm 11, FFmpeg con libx264 y un navegador compatible con H.264. En una terminal POSIX, ejecuta lo siguiente desde la raíz.

```sh
npm ci --ignore-scripts
npm run setup
npm run build
npm run dev
```

Abre [el sitio local](http://127.0.0.1:6216/). El primer arranque prepara 600 recortes de entrenamiento, cinco vídeos, un SVM local y el catálogo D1/R2 mediante Wrangler. Control+C detiene el proceso. Los datos quedan en `.local` y la clave de importación se genera fuera de Git.

Elige **Dispatch lane**, **Carton** y la ventana de 5 a 10 segundos. Observa el cruce a los 9,20 s. Cambia entre el clip y la fuente, verifica la huella del archivo, prueba el perfil de revisor y vuelve a abrir el enlace. En otra terminal ejecuta `npm run mcp -- --all` para comprobar los clips mediante MCP.

## Qué salió bien y qué falló

Los tres vídeos de ajuste pasaron de 18 a 20 coincidencias sobre 20. En dos vídeos reservados hubo 13 coincidencias sobre 15, sin detecciones adicionales de cruce. Dos cajas superpuestas quedaron fuera. En **Evaluation** el rectángulo ámbar señala esas etiquetas de referencia. Las métricas de fotogramas y cruces son diferentes.

Ejecuta `npm run lint`, `npm run pytests`, `npm test`, `npm run e2e` y `uv run --frozen python -m vision.proof`. Indica la ruta de Chrome para las pruebas del navegador como se explica en [el README en inglés](README.md#tests-and-evidence). `npm run measure` guarda una medición nueva.

No funciona como sistema de videovigilancia. No usa cámaras, vídeos de terceros, servicios contratados ni reconocimiento de personas. La licencia MIT se aplica al trabajo original y al modelo entrenado con estos datos. La revisión personal sigue pendiente. Consulta el [registro de asistencia](docs/AI-ASSISTANCE.md).
