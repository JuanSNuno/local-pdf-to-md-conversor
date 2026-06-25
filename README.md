# 📄 PDF to MD

Herramienta local para convertir archivos PDF a Markdown con soporte completo para:

- ✅ **Texto** — extracción precisa con preservación de estructura
- ✅ **Tablas** — convertidas a tablas Markdown nativas
- ✅ **Imágenes** — extraídas como archivos separados y referenciadas en el `.md`
- ✅ **Fórmulas** — renderizadas en LaTeX (`$...$` inline, `$$...$$` display)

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
pdf-to-md convert documento.pdf
pdf-to-md convert documento.pdf -o ./salida
pdf-to-md convert documento.pdf --no-images
pdf-to-md convert documento.pdf --max-pages 10
pdf-to-md convert documento.pdf --langs "es,en"
```

### Convertir un directorio completo

```bash
pdf-to-md batch ./pdfs -o ./markdown_output
pdf-to-md batch ./pdfs -o ./markdown_output --recursive
pdf-to-md batch ./pdfs -o ./markdown_output --no-images
```

### Ver información del sistema

```bash
pdf-to-md info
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
| `--max-pages N` | Convertir solo las primeras N páginas |
| `--langs "en,es"` | Idiomas para OCR |
| `-r, --recursive` | Buscar PDFs en subdirectorios (solo `batch`) |

## 🏗 Arquitectura

```
pdf_to_md/
├── __init__.py       # Versión del paquete
├── cli.py            # Interfaz de línea de comandos (Click + Rich)
└── converter.py      # Motor de conversión (Marker)
```

- **Motor:** [marker-pdf](https://github.com/VikParuchuri/marker) — usa modelos de deep learning (Surya para layout, Nougat para ecuaciones)
- **CLI:** [Click](https://click.palletsprojects.com/) + [Rich](https://github.com/Textualize/rich) para una experiencia de terminal moderna

## 📋 Requisitos

- Python ≥ 3.10
- ~2 GB de espacio para modelos (descargados automáticamente)
- GPU NVIDIA (opcional, acelera significativamente la conversión)
