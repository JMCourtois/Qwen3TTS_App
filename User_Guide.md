# User Guide

## 1. Que hace esta herramienta

`qwen-local-tts` es una CLI local para clonar una voz a partir de un audio de referencia y luego generar audios usando esa voz.

Formato por defecto de salida:

- `.mp3`

Formato de referencia recomendado:

- `.mp3` o `.wav`

La idea es simple:

1. Pones un audio de referencia.
2. Le das el texto exacto de ese audio, o dejas que una ASR local lo intente transcribir.
3. La herramienta registra esa voz como un perfil reutilizable.
4. Luego puedes generar tantos audios como quieras con `speak`, `preview` o `batch`.

Todo queda en carpetas locales claras dentro del proyecto.

## 2. Como funciona por dentro, explicado de forma simple

Cuando ejecutas:

```bash
qwen-local-tts voices add --name "mi-voz" --audio assets/reference_audio/mi_voz.wav --transcript "Hola, esta es mi voz."
```

la herramienta hace esto:

1. Valida que el audio exista.
2. Lo convierte o normaliza a WAV interno sin tocar tu archivo original.
3. Guarda una copia gestionada del audio en `assets/reference_audio/`.
4. Guarda el perfil de voz en `cache/voices/<nombre>/profile.json`.
5. Guarda el transcript en `cache/voices/<nombre>/transcript.txt`.
6. Intenta construir un prompt reutilizable de clonacion con:
   - `create_voice_clone_prompt(...)`
7. Guarda ese prompt cacheado en:
   - `cache/voices/<nombre>/prompts/`

Despues, cuando ejecutas:

```bash
qwen-local-tts speak --voice "mi-voz" --text "Texto nuevo"
```

la herramienta:

1. Carga el modelo configurado.
2. Carga el prompt cacheado de esa voz si existe.
3. Genera audio con:
   - `generate_voice_clone(...)`
4. Escribe el audio final en `outputs/audio/`
5. Escribe un JSON de metadatos en `outputs/metadata/`

## 3. Donde colocar los archivos

Usa siempre estas carpetas:

- Audio de referencia: `assets/reference_audio/`
- Textos sueltos: `inputs/text/`
- CSV de lotes: `inputs/batch/`
- Audios generados: `outputs/audio/`
- Metadatos JSON: `outputs/metadata/`
- Cache de voces: `cache/voices/`
- Cache local de modelos descargados por esta CLI: `cache/models/`
- Logs: `logs/`

## 4. Flujo recomendado en terminal

### Preparar el entorno

```bash
cd "/Users/jean/Documents/Halfway/Coding/Github Projects/Qwen3TTS_App"
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .
```

Dependencia recomendada del sistema para trabajar con MP3:

```bash
brew install ffmpeg
```

ASR opcional:

```bash
pip install -e '.[asr]'
```

Inicializar el proyecto:

```bash
qwen-local-tts init
qwen-local-tts doctor
```

## 5. Primer uso rapido

### Paso 1. Coloca tu audio

Pon tu audio aqui:

```text
assets/reference_audio/mi_voz.mp3
```

### Paso 2. Registra la voz

Con transcript manual:

```bash
qwen-local-tts voices add \
  --name "mi-voz" \
  --audio assets/reference_audio/mi_voz.mp3 \
  --transcript "Hola, esta es una grabacion de referencia para clonar mi voz."
```

Con transcript desde archivo:

```bash
qwen-local-tts voices add \
  --name "mi-voz" \
  --audio assets/reference_audio/mi_voz.wav \
  --transcript-file inputs/text/mi_voz_transcript.txt
```

Con ASR local:

```bash
qwen-local-tts voices add \
  --name "mi-voz" \
  --audio assets/reference_audio/mi_voz.mp3 \
  --auto-transcribe
```

### Paso 3. Genera un audio

```bash
qwen-local-tts speak \
  --voice "mi-voz" \
  --text "Este audio ha sido generado en local usando mi perfil de voz." \
  --out outputs/audio/mi_prueba.mp3
```

## 6. Uso con archivo de texto

Pon el texto aqui:

```text
inputs/text/guion.txt
```

Luego:

```bash
qwen-local-tts speak \
  --voice "mi-voz" \
  --text-file inputs/text/guion.txt \
  --out outputs/audio/guion.mp3
```

## 7. Uso por lotes

Pon el CSV aqui:

```text
inputs/batch/lote.csv
```

Ejemplo de CSV:

```csv
text,filename,language
"Hola, este es el primer audio","linea-01","Spanish"
"Hola, este es el segundo audio","linea-02","Spanish"
```

Ejecuta:

```bash
qwen-local-tts batch \
  --voice "mi-voz" \
  --input inputs/batch/lote.csv \
  --output-dir outputs/audio/lote-01
```

## 8. Como usar el modelo 1.7B

### Que es

El modelo `Qwen/Qwen3-TTS-12Hz-1.7B-Base` es la variante Base mas grande de Qwen3-TTS para voice cloning.

En esta CLI:

- el modelo por defecto es `Qwen/Qwen3-TTS-12Hz-0.6B-Base`
- el modelo grande soportado es `Qwen/Qwen3-TTS-12Hz-1.7B-Base`

Regla simple:

- `0.6B` = mejor para empezar, menos pesado
- `1.7B` = mas pesado, normalmente mas interesante si priorizas calidad sobre velocidad

### Como activarlo de forma recomendable

La forma mas limpia es descargarlo dentro del proyecto y dejarlo como modelo por defecto:

```bash
qwen-local-tts models pull \
  --model Qwen/Qwen3-TTS-12Hz-1.7B-Base \
  --set-default
```

Despues compruebalo:

```bash
qwen-local-tts models current
```

### Donde se guarda

Si lo descargas con la CLI, se guarda en:

```text
cache/models/Qwen-Qwen3-TTS-12Hz-1.7B-Base/
```

Ese comportamiento viene del `model_cache_dir = "cache/models"` configurado en `config/config.toml`.

### Como usarlo solo en una ejecucion

Sin cambiar el modelo por defecto:

```bash
qwen-local-tts speak \
  --voice "mi-voz" \
  --text "Prueba puntual con el modelo grande." \
  --model Qwen/Qwen3-TTS-12Hz-1.7B-Base
```

Si quieres que siga siendo totalmente predecible y local dentro del proyecto, es mejor usar antes `models pull` y luego pasar la ruta local:

```bash
qwen-local-tts speak \
  --voice "mi-voz" \
  --text "Prueba puntual con el modelo grande." \
  --model cache/models/Qwen-Qwen3-TTS-12Hz-1.7B-Base
```

### Como dejarlo fijo como modelo por defecto

Opcion 1, por CLI:

```bash
qwen-local-tts models set-default \
  --model cache/models/Qwen-Qwen3-TTS-12Hz-1.7B-Base
```

Opcion 2, editando `config/config.toml`:

```toml
default_model = "cache/models/Qwen-Qwen3-TTS-12Hz-1.7B-Base"
```

## 9. Cuanto ocupa el modelo 1.7B

A fecha de **15 de marzo de 2026**, la pagina oficial de archivos de Hugging Face para `Qwen/Qwen3-TTS-12Hz-1.7B-Base` muestra:

- tamaño total del repositorio del modelo: **4.54 GB**
- archivo principal `model.safetensors`: **3.86 GB**

Como referencia, el `0.6B` muestra:

- tamaño total del repositorio: **2.52 GB**
- `model.safetensors`: **1.83 GB**

Eso significa que el `1.7B` ocupa bastante mas espacio que el `0.6B`, tanto en descarga como en cache local.

Importante:

- esos tamaños pueden cambiar si el repositorio del modelo cambia
- ademas del peso del modelo, necesitas espacio adicional para entorno Python, caches y archivos generados

## 10. Diferencia importante: descarga controlada vs descarga automatica

Hay dos formas de usar un modelo:

### Opcion A. Recomendada: descargarlo con esta CLI

```bash
qwen-local-tts models pull --model Qwen/Qwen3-TTS-12Hz-1.7B-Base --set-default
```

Ventajas:

- queda dentro del proyecto
- sabes exactamente donde esta
- es mas facil moverlo, borrarlo o hacer backup

### Opcion B. Pasar directamente el model id

```bash
qwen-local-tts speak --voice "mi-voz" --text "Hola" --model Qwen/Qwen3-TTS-12Hz-1.7B-Base
```

Esto puede hacer que las librerias subyacentes descarguen el modelo a la cache por defecto de Hugging Face fuera del proyecto.

Si quieres orden y rutas predecibles, usa siempre `models pull`.

## 11. Como ver que modelo esta usando la app

```bash
qwen-local-tts models current
```

Tambien puedes listar los modelos recomendados:

```bash
qwen-local-tts models show
```

## 12. Como ver las voces guardadas

```bash
qwen-local-tts voices list
qwen-local-tts voices inspect --name "mi-voz"
```

## 13. Donde mirar las salidas

Cuando generas audio, busca aqui:

- Audio generado: `outputs/audio/`
- JSON de metadatos: `outputs/metadata/`

Ejemplo:

```text
outputs/audio/mi_prueba.mp3
outputs/metadata/mi_prueba-20260315-153000.json
```

## 14. Si algo va lento

Ejecuta:

```bash
qwen-local-tts doctor
```

Ese comando te dira:

- si estas en `.venv`
- si PyTorch esta instalado
- si `qwen-tts` esta instalado
- si `mps` esta disponible
- si esta usando `cpu`
- si faltan dependencias opcionales

En Mac Apple Silicon la app intenta usar:

1. `mps` si esta disponible y pasa una prueba basica
2. `cpu` si `mps` no esta disponible o falla

## 15. Comandos utiles de uso diario

Inicializar:

```bash
qwen-local-tts init
```

Diagnostico:

```bash
qwen-local-tts doctor
```

Ver config:

```bash
qwen-local-tts config show
qwen-local-tts config path
```

Ver voces:

```bash
qwen-local-tts voices list
```

Borrar una voz:

```bash
qwen-local-tts voices remove --name "mi-voz"
```

Preview rapido:

```bash
qwen-local-tts preview --voice "mi-voz" --text "Prueba rapida"
```

## 16. Consejos practicos

- Usa un audio de referencia limpio y corto.
- Si puedes, proporciona el transcript exacto.
- Si no tienes transcript, usa `--auto-transcribe` solo como comodidad, no como garantia de maxima calidad.
- Si quieres un proyecto ordenado, descarga los modelos con `models pull`.
- Si vas a cambiar mucho entre `0.6B` y `1.7B`, usa `models set-default` o el flag `--model` segun te convenga.

## 17. Fuentes externas consultadas para el modelo 1.7B

- Repositorio oficial Qwen3-TTS en GitHub:
  - https://github.com/QwenLM/Qwen3-TTS
- Pagina oficial del modelo `Qwen/Qwen3-TTS-12Hz-1.7B-Base`:
  - https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base
- Pagina oficial de archivos del modelo `1.7B`:
  - https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/main
- Pagina oficial de archivos del modelo `0.6B`:
  - https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/tree/main
