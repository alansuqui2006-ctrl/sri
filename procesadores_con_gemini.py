
import csv
import os
import time
from bs4 import BeautifulSoup
from google import genai
from google.genai import types
from playwright.sync_api import sync_playwright
from pydantic import BaseModel

URL = "https://tecnomegastore.ec/category/1/3N231-procesadores"


class ProcesadorIntel(BaseModel):
    nombre: str
    precio: str
    codigo: str
    marca: str = "Intel"


class ListaProcesadores(BaseModel):
    procesadores: list[ProcesadorIntel]


def obtener_texto_pagina(url: str) -> str:
    print("1. Abriendo la página con Playwright...")
    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        pagina = navegador.new_page()
        pagina.goto(url, wait_until="networkidle", timeout=60000)
        pagina.wait_for_timeout(4000)
        pagina.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pagina.wait_for_timeout(3000)
        html = pagina.content()
        navegador.close()

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "svg", "noscript"]):
        tag.decompose()

    texto_limpio = "\n".join(
        linea.strip() for linea in soup.get_text("\n").splitlines() if linea.strip()
    )
    return texto_limpio[:25000]


def extraer_con_gemini(texto_pagina: str) -> list[ProcesadorIntel]:
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError(
            "Falta GEMINI_API_KEY. Configúrala en la terminal antes de ejecutar."
        )

    print("2. Enviando la información a Gemini para extraer solo procesadores Intel...")
    cliente = genai.Client()

    prompt = f"""
Analiza el siguiente texto extraído de una tienda de procesadores y devuelve
ÚNICAMENTE los productos de la marca Intel.

Para cada procesador Intel, extrae:
- nombre: nombre completo o modelo del procesador
- precio: precio tal como aparezca (o "No visible" si no aparece)
- codigo: código, SKU o modelo (o "Sin código" si no aparece)
- marca: siempre "Intel"

Evita duplicados.

TEXTO DE LA PÁGINA:
{texto_pagina}
"""

    respuesta = None
    for intento in range(1, 4):
        try:
            respuesta = cliente.models.generate_content(
                model="gemini-3.8-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ListaProcesadores,
                    temperature=0.1,
                ),
            )
            break
        except Exception as e:
            if "503" in str(e) and intento < 3:
                espera = intento * 5
                print(
                    f"Modelo ocupado (503). Reintentando en {espera}s (intento {intento}/3)..."
                )
                time.sleep(espera)
            else:
                raise

    resultado: ListaProcesadores = respuesta.parsed
    return resultado.procesadores if resultado else []


def main():
    texto = obtener_texto_pagina(URL)
    productos = extraer_con_gemini(texto)

    print(f"\n3. Procesadores Intel estructurados por Gemini: {len(productos)}\n")
    for item in productos:
        print(
            f"- {item.nombre} | Código: {item.codigo} | Precio: {item.precio} | Marca: {item.marca}"
        )

    archivo_salida = "procesadores_intel_gemini.csv"
    with open(archivo_salida, "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(
            f, fieldnames=["Nombre", "Precio", "Codigo", "Marca"], delimiter=";"
        )
        escritor.writeheader()
        for item in productos:
            escritor.writerow(
                {
                    "Nombre": item.nombre,
                    "Precio": item.precio,
                    "Codigo": item.codigo,
                    "Marca": item.marca,
                }
            )

    print(f"\n4. ¡Listo! Guardado en {archivo_salida}")


if __name__ == "__main__":
    main()