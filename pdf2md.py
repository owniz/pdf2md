#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf", "pymupdf4llm"]
# ///
"""Convierte un PDF con texto a Markdown compacto para dárselo a una IA.

    ./pdf2md.py documento.pdf             -> documento.md
    ./pdf2md.py documento.pdf --dividir   -> además documento/ con un .md por capítulo
"""
import argparse
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from statistics import median

import pymupdf
import pymupdf4llm

HUECO = re.compile(r"(?<=\S) {3,}(?=\S)")
TITULO = re.compile(r"^#+ ")
CAPITULO = re.compile(
    r"^#+ (art[ií]culo|cap[ií]tulo|secci[oó]n|t[ií]tulo|anexo|condiciones|\d+\s*[.\-)](?!\d))", re.I
)
# «Artículo N» suelto en negrita: es un título aunque el PDF no lo distinga por tamaño
NEGRITA = re.compile(r"^\*\*(art[ií]culo|cap[ií]tulo|secci[oó]n|anexo)\s+[\divxlc]+\b[^*]*\*\*$", re.I)


def compacto(texto):
    """Solo letras y números, para comparar textos sin formato ni espacios."""
    return re.sub(r"[\W_]+", "", re.sub(r"</?\w+>", "", texto)).lower()


def pagina_layout(pagina):
    """Texto de la página colocando cada palabra según su posición, con las columnas alineadas."""
    palabras = [w[:5] for w in pagina.get_text("words")]
    if not palabras:
        return ""
    # algo menos que la letra media, para que un texto ancho no empuje la columna siguiente
    ancho = 0.9 * median((x1 - x0) / len(t) for x0, _, x1, _, t in palabras)
    alto = median(y1 - y0 for _, y0, _, y1, _ in palabras)
    filas = []  # [centro vertical, palabras]
    for w in sorted(palabras, key=lambda w: w[1] + w[3]):
        centro = (w[1] + w[3]) / 2
        if filas and centro - filas[-1][0] < alto / 2:
            filas[-1][1].append(w)
        else:
            filas.append([centro, [w]])
    lineas, anterior = [], None
    for centro, fila in filas:
        if anterior is not None and centro - anterior > alto * 1.6:
            lineas.append("")
        anterior = centro
        linea, fin = "", 0
        for x0, _, x1, _, t in sorted(fila):
            if not linea or x0 - fin > ancho * 3:  # hueco entre columnas
                linea = linea.ljust(max(round(x0 / ancho), len(linea) + 3 if linea else 0))
            else:
                linea += " "
            linea, fin = linea + t, x1
        lineas.append(linea)
    return "\n".join(lineas)


def paginas_layout(pdf):
    with pymupdf.open(pdf) as doc:
        return [pagina_layout(p) for p in doc]


def quitar_repetidos(paginas):
    """Quita cabeceras, pies y números de página: líneas de los bordes que salen en media obra.

    Devuelve las páginas limpias y las líneas quitadas, una vez cada una y sin los números de página.
    """
    def clave(linea):
        return re.sub(r"\d+", "0", re.sub(r"[^\w/]+", "", linea))

    def bordes(lineas):
        llenas = [i for i, l in enumerate(lineas) if l.strip()]
        return set(llenas[:3] + llenas[-3:])

    troceadas = [p.splitlines() for p in paginas]
    veces = Counter()
    for lineas in troceadas:
        veces.update({clave(lineas[i]) for i in bordes(lineas)})
    minimo = max(3, len(paginas) / 2)
    limpias, quitadas = [], {}
    for lineas in troceadas:
        fuera = {i for i in bordes(lineas) if veces[clave(lineas[i])] >= minimo}
        limpias.append("\n".join(l for i, l in enumerate(lineas) if i not in fuera))
        for i in sorted(fuera):
            if re.search(r"[^\W\d_]{3}", lineas[i]):
                quitadas.setdefault(clave(lineas[i]), re.sub(r"\s+", " ", lineas[i]).strip())
    return limpias, list(quitadas.values())


def columnas_rotas(md, layout):
    """True si hay filas de una tabla sin bordes cuyas celdas han quedado separadas en el Markdown."""
    junto = compacto(md)
    rotas = [l.strip() for l in layout.splitlines() if HUECO.search(l.strip()) and compacto(l) not in junto]
    if len(rotas) < 3:
        return False
    # Dos columnas de prosa (revistas, artículos): ahí el Markdown es el que lee bien.
    return median(min(map(len, HUECO.split(l))) for l in rotas) < 40


def desde_layout(md, layout):
    """La página con sus filas originales, marcando los títulos que detectó el Markdown."""
    titulos = {compacto(l) for l in md.splitlines() if TITULO.match(l)}
    lineas = [l.rstrip() for l in layout.splitlines()]
    sangria = min((len(l) - len(l.lstrip()) for l in lineas if l), default=0)
    return "\n".join(
        f"\n### {l.strip()}\n" if l and compacto(l) in titulos else l[sangria:] for l in lineas
    )


def limpiar(md):
    lineas = []
    for l in re.sub(r"</?u>", "", md).splitlines():
        l = l.rstrip()
        if len(l) < 120 and NEGRITA.match(l):
            l = "### " + l
        if TITULO.match(l):
            l = re.sub(r" {2,}", " ", l.replace("**", ""))
        lineas.append(l)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)).strip()


def unir(paginas):
    """Junta las páginas, cosiendo los párrafos cortados por el salto."""
    texto = ""
    for p in filter(None, paginas):
        cortado = re.search(r"[\w,;]$", texto) and p[0].islower()
        texto += (" " if cortado else "\n\n") + p
    return texto.strip() + "\n"


def convertir(pdf):
    layouts = paginas_layout(pdf)
    vacias = [n for n, p in enumerate(layouts, 1) if len(compacto(p)) < 20]
    if len(vacias) > len(layouts) / 2:
        sys.exit("El PDF parece escaneado. Pásale antes: ocrmypdf -l spa entrada.pdf salida.pdf")
    if vacias:
        print(f"Aviso: páginas sin texto (¿imágenes?): {vacias}", file=sys.stderr)

    trozos = pymupdf4llm.to_markdown(str(pdf), page_chunks=True, use_ocr=False)
    mds, cabeceras = quitar_repetidos([t["text"] for t in trozos])
    layouts, _ = quitar_repetidos(layouts)
    paginas, rescatadas = [], []
    for n, (md, layout) in enumerate(zip(mds, layouts, strict=True), 1):
        if columnas_rotas(md, layout):
            rescatadas.append(n)
            paginas.append(limpiar(desde_layout(md, layout)))
        else:
            paginas.append(re.sub(r"(?<=\S) {2,}", " ", limpiar(md)))
    if rescatadas:
        print(f"Tablas sin bordes conservadas en columnas, páginas: {rescatadas}", file=sys.stderr)
    return "\n\n".join(cabeceras + [unir(paginas)])


def dividir(texto, carpeta):
    """Un archivo por capítulo y un _indice.md para saber cuál pedir."""
    partes = [[]]
    for l in texto.splitlines():
        if CAPITULO.match(l):
            partes.append([])
        partes[-1].append(l)
    partes = [p for p in partes if any(l.strip() for l in p)]
    if len(partes) < 2:
        print("No encuentro capítulos por los que dividir.", file=sys.stderr)
        return
    carpeta.mkdir(exist_ok=True)
    if any(carpeta.iterdir()):
        sys.exit(f"{carpeta}/ ya tiene archivos; bórrala o muévela antes de dividir.")
    indice = []
    for n, p in enumerate(partes):
        titulo = TITULO.sub("", next(l for l in p if l.strip()))
        plano = unicodedata.normalize("NFKD", titulo).encode("ascii", "ignore").decode().lower()
        nombre = f"{n:02}-{re.sub(r'[^a-z0-9]+', '-', plano).strip('-')[:50].strip('-')}.md"
        cuerpo = "\n".join(p).strip() + "\n"
        (carpeta / nombre).write_text(cuerpo, encoding="utf-8")
        indice.append(f"- [{titulo}]({nombre}) ({len(cuerpo)} caracteres)")
    (carpeta / "_indice.md").write_text("\n".join(indice) + "\n", encoding="utf-8")
    print(f"{carpeta}/: {len(partes)} partes y _indice.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--dividir", action="store_true", help="un .md por capítulo")
    args = ap.parse_args()
    texto = convertir(args.pdf)
    destino = args.pdf.with_suffix(".md")
    destino.write_text(texto, encoding="utf-8")
    print(f"{destino}: {len(texto)} caracteres")
    if args.dividir:
        dividir(texto, args.pdf.with_suffix(""))


if __name__ == "__main__":
    main()
