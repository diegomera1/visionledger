# Guía de estudio de VisionLedger

## Explicación de un minuto

En una bodega simulada quiero saber qué carga cruzó una línea y cuándo. Genero vídeos propios con etiquetas de referencia. Entreno un clasificador con recortes distintos. Analizo los vídeos comprimidos, agrupo detecciones por trayectoria y extraigo evidencia temporal. El visor permite comparar el resultado con el original y comprobar si la cita apunta al fotograma correcto.

El caso más útil para explicar en una entrevista son las dos cajas superpuestas que el detector omitió. La precisión de 13 aciertos entre 13 predicciones convive con una cobertura de solo 13 cruces entre 15 etiquetas esperadas.

## Archivos y decisiones

1. `vision/objects.py` dibuja caras, profundidad y etiquetas procedurales. `vision/synthetic.py` define movimiento, luz y un obstáculo. Compara las semillas con las de `vision/classifier.py`.
2. `vision/classifier.py` combina gradientes HOG, color y proporción de la región. Averigua por qué es posible aprender un patrón sintético que falle con una caja real.
3. `vision/detector.py` compara con el fondo vacío, une regiones, busca separaciones y asigna cada observación a una trayectoria. Cambiar un umbral afecta tanto falsos positivos como omisiones.
4. `vision/evaluation.py` compara clase, tiempo e intersección sobre unión. Una predicción duplicada no puede recibir dos aciertos por una sola etiqueta.
5. `vision/build.py` corta el clip y genera la imagen. `vision/proof.py` compara con los fotogramas vecinos. Demuestra a mano que el fotograma 107 equivale a 5,35 s con 20 fps.
6. `worker/ingest.ts` prepara objetos y valida el conjunto antes de activar el lote en D1. `worker/media.ts` resuelve una petición HTTP parcial. `src/Review.tsx` registra una decisión humana condicionada a la revisión anterior.
7. `vision/tools.py` limita las consultas MCP. `vision/client.py` abre otro proceso, lista sus capacidades, solicita evidencia y comprueba la referencia.

## Ejercicios para Diego

- Ejecuta `npm run measure` y compara los fotogramas omitidos con el informe. Justifica por qué la latencia puede cambiar aunque coincidan las detecciones.
- Escribe una prueba con dos predicciones sobre la misma caja y cambia el margen temporal de 250 a 100 ms. Calcula primero el resultado esperado en papel.
- Prepara un conjunto adicional con una dirección de marcha opuesta. Registra el resultado antes de modificar el seguimiento. Reserva otras escenas sin utilizar para validar la corrección.
- Añade una tercera herramienta MCP que solo devuelva las métricas. Debe rechazar URL, rutas locales y campos imprevistos. Comprueba que los permisos del proceso siguen siendo de lectura.
- Introduce un desplazamiento controlado de un fotograma en una copia temporal de un clip y demuestra qué prueba detecta el problema.

## Preguntas de entrevista y depuración

- ¿Qué diferencia hay entre reconocer un objeto en 60 fotogramas y registrar un solo cruce?
- ¿Qué información puede perderse al normalizar la imagen a 64 × 64 píxeles?
- ¿Por qué 9 votos de 9 no son una probabilidad calibrada?
- El clip tiene una huella válida, pero muestra otro paquete. Rastrea lote, identificador, intervalo y comparación espacial antes de cambiar la interfaz.
- ¿Por qué es correcto rechazar una edición concurrente con HTTP 409? Explica cómo recuperas el historial.
- Describe qué ocurre si R2 recibe el archivo y luego falla la importación en D1. ¿Cómo impedirías borrar una evidencia que todavía está referenciada?

## Revisión

Codex generó la primera implementación, las escenas, las verificaciones y los textos. El [registro de pruebas](evidence.md) distingue ajuste y validación reservada. Diego aún debe explicar los límites y resolver los ejercicios. Documenta un cambio propio, la prueba anterior, el resultado y lo que aún no has verificado.
