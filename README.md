# pdf2md

Convierte un PDF con texto a Markdown compacto, para dárselo a una IA gastando menos tokens que adjuntando el PDF.

Usa [`pymupdf4llm`](https://github.com/pymupdf/pymupdf4llm) y le añade:

- **Sin repeticiones:** quita los números de página y deja una sola vez las cabeceras y pies que se repiten.
- **Tablas sin bordes:** detecta las páginas donde los conceptos se separarían de sus importes y conserva en ellas las columnas originales.
- **Párrafos enteros:** une los que quedan cortados por un salto de página.
- **División por capítulos:** opcional, con un índice, para pasarle a la IA solo lo que haga falta.

## Requisitos

Solo [`uv`](https://docs.astral.sh/uv/), que instala las dependencias de Python en la primera ejecución.

## Uso

```bash
git clone https://github.com/owniz/pdf2md.git
cd pdf2md
./pdf2md.py documento.pdf
```

Crea `documento.md` junto al PDF. Si ya existe, lo sobrescribe.

En Windows, lánzalo con `uv run pdf2md.py documento.pdf`. Solo se ha probado en Linux.

Para dividirlo además por capítulos:

```bash
./pdf2md.py documento.pdf --dividir
```

```
documento.md
documento/
├── _indice.md
├── 00-condiciones-generales.md
├── 01-articulo-1-definiciones.md
└── ...
```

Si la carpeta `documento/` ya tiene archivos, no los toca: se detiene y avisa.

Divide por los títulos que empiezan por artículo, capítulo, sección, título, anexo, condiciones o un número (`1.`, `2.-`).

## Cómo usarlo con una IA

1. Pásale `_indice.md` y tu pregunta, y que diga qué capítulos necesita.
2. Pásale solo esos capítulos.

En contratos y pólizas, incluye siempre las definiciones, las exclusiones y los límites. Sin ellos, la respuesta puede ser errónea.

## Limitaciones

- **PDF escaneados:** no hace OCR. Si la mayoría de las páginas no tiene texto, se detiene. Pásale antes [`ocrmypdf`](https://github.com/ocrmypdf/OCRmyPDF):

  ```bash
  ocrmypdf -l spa entrada.pdf salida.pdf
  ```

- **Imágenes:** no pasan al Markdown los gráficos, las firmas ni los sellos.
- **Tablas complejas:** las celdas combinadas pueden salir partidas. Comprueba las cifras importantes con el PDF.
- **Pruebas:** la detección de tablas y capítulos se ha ajustado con un contrato en español. Con otros tipos de documento, revisa el resultado.

## Licencia

[GPL-3.0](LICENSE). La dependencia PyMuPDF se distribuye bajo AGPL-3.0 o licencia comercial.
