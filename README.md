# 📄 Files to MD

Herramienta local para convertir archivos **PDF** y **DOCX** a Markdown con soporte completo para:

- ✅ **Texto** — extracción precisa con preservación de estructura
- ✅ **Tablas** — convertidas a tablas Markdown nativas
- ✅ **Imágenes** — extraídas como archivos separados y referenciadas en el `.md`
- ✅ **Fórmulas** — renderizadas en LaTeX (`$...$` inline, `$$...$$` display)

> **PDF** usa modelos de deep learning (marker). **DOCX** usa una ruta ligera
> (mammoth + markdownify) que **no** requiere modelos ni GPU.

## 📥 Formatos soportados

| Formato | Motor | Modelos ML | Velocidad | Notas |
|---------|-------|:---------:|-----------|-------|
| `.pdf` | marker-pdf | Sí (~2 GB) | Lenta (segundos/páginas) | Soporta `--max-pages` y `--langs` (OCR) |
| `.docx` | mammoth + markdownify | No | Instantánea | `--max-pages` y `--langs` se ignoran |

> **Word legacy `.doc`** (formato binario antiguo) **no** está soportado —
> ábrelo en Word y guárdalo como `.docx` primero.

El mismo comando (`convert` / `batch`) detecta el formato por la extensión, así
que no hay que hacer nada distinto para PDF o DOCX.

## ⚡ Instalación

### 1. Crear entorno virtual (recomendado)

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/macOS
source venv/bin/activate
```

### 2. Instalar dependencias

```bash
pip install -e .
```

> **Nota:** `marker-pdf` descargará automáticamente los modelos de deep learning la primera vez que se ejecute (~1-2 GB). Requiere Python 3.10+.

### 3. GPU (opcional pero recomendado)

Si tienes GPU NVIDIA, instala PyTorch con CUDA para acelerar la conversión:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

## 🚀 Uso

### Convertir un archivo

```bash
files-to-md convert documento.pdf
files-to-md convert documento.docx
files-to-md convert documento.pdf -o ./salida
files-to-md convert documento.pdf --no-images
files-to-md convert documento.pdf --max-pages 10
files-to-md convert documento.pdf --langs "es,en"
```

> `--max-pages` y `--langs` solo aplican a PDF (son opciones de OCR) y se
> ignoran en DOCX.

### Convertir un directorio completo

Procesa todos los `.pdf` y `.docx` del directorio:

```bash
files-to-md batch ./docs -o ./markdown_output
files-to-md batch ./docs -o ./markdown_output --recursive
files-to-md batch ./docs -o ./markdown_output --no-images
```

### Ver información del sistema

```bash
files-to-md info
```

## 📁 Estructura de salida

```
output/
├── documento.md              # Archivo Markdown convertido
├── documento_images/         # Imágenes extraídas
│   ├── image_001.png
│   ├── image_002.png
│   └── ...
├── otro_documento.md
└── otro_documento_images/
    └── ...
```

Las imágenes se referencian automáticamente en el Markdown:

```markdown
![](documento_images/image_001.png)
```

## 📐 Fórmulas

Las fórmulas matemáticas se convierten a LaTeX:

- **Inline:** `$E = mc^2$`
- **Display:**
  ```
  $$
  \int_0^\infty e^{-x^2} dx = \frac{\sqrt{\pi}}{2}
  $$
  ```

## 🔧 Opciones

| Opción | Descripción |
|--------|-------------|
| `-o, --output-dir` | Directorio de salida |
| `--no-images` | No extraer imágenes como archivos separados |
| `--max-pages N` | Convertir solo las primeras N páginas (**solo PDF**) |
| `--langs "en,es"` | Idiomas para OCR (**solo PDF**) |
| `-r, --recursive` | Buscar documentos en subdirectorios (solo `batch`) |

## 🏗 Arquitectura

```
files_to_md/
├── __init__.py       # Versión del paquete
├── cli.py            # Interfaz de línea de comandos (Click + Rich)
└── converter.py      # Motores de conversión + dispatch por extensión
```

- **PDF:** [marker-pdf](https://github.com/VikParuchuri/marker) — modelos de deep learning (Surya para layout, Nougat para ecuaciones)
- **DOCX:** [mammoth](https://github.com/mwilliamson/python-mammoth) (docx → HTML) + [markdownify](https://github.com/matthewwithanm/python-markdownify) (HTML → Markdown), ruta ligera sin modelos
- **CLI:** [Click](https://click.palletsprojects.com/) + [Rich](https://github.com/Textualize/rich) para una experiencia de terminal moderna

## 📋 Requisitos

- Python ≥ 3.10
- ~2 GB de espacio para modelos (solo PDF, descargados automáticamente)
- GPU NVIDIA (opcional, solo acelera PDF; DOCX no la usa)
