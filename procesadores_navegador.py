import csv
import re
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

URL = "https://tecnomegastore.ec/category/1/3N231-procesadores"

print("1. Abriendo el navegador del robot...")
with sync_playwright() as p:
    # headless=False abre la ventana visible para que veas que sí carga la tienda
    navegador = p.chromium.launch(headless=False)
    pagina = navegador.new_page()

    print("2. Entrando a TecnomegaStore...")
    pagina.goto(URL, wait_until="networkidle", timeout=60000)

    # Esperamos un poco y bajamos para que carguen más productos si hace falta
    pagina.wait_for_timeout(4000)
    pagina.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    pagina.wait_for_timeout(3000)

    html = pagina.content()
    navegador.close()

print("3. Leyendo los procesadores Intel que aparecieron en pantalla...")
soup = BeautifulSoup(html, "html.parser")

encontrados = []
vistos = set()

for bloque in soup.find_all(["div", "article", "li", "a"]):
    texto = " ".join(bloque.get_text(" ", strip=True).split())

    # Buscamos bloques de tamaño razonable que mencionen INTEL y tengan algún número de precio
    if "INTEL" in texto.upper() and 15 < len(texto) < 350:
        precio_match = re.search(r"(?:US\$|\$|USD)?\s*(\d{2,4}(?:[.,]\d{2}))", texto)
        if not precio_match:
            continue

        # Buscamos un nombre corto/claro
        titulo = bloque.find(["h1", "h2", "h3", "h4", "p", "span"])
        nombre = titulo.get_text(" ", strip=True) if titulo else ""
        if not nombre or len(nombre) > 140:
            # Si el texto completo empieza con algo parecido a Intel/Procesador, tomamos una parte corta
            nombre = texto[:90]

        precio = f"${precio_match.group(1)}"

        # Intentamos detectar código / SKU si aparece escrito
        codigo_match = re.search(
            r"(?:C[oó]digo|SKU|Ref\.?|Part\s*Number|Modelo)[:\s#-]*([A-Z0-9._-]+)",
            texto,
            re.IGNORECASE,
        )
        codigo = codigo_match.group(1) if codigo_match else "Revisar en ficha"

        clave = (nombre, precio)
        if clave not in vistos:
            vistos.add(clave)
            encontrados.append({
                "Nombre": nombre,
                "Precio": precio,
                "Codigo": codigo,
                "Marca": "Intel",
            })

print(f"\n4. Procesadores Intel encontrados: {len(encontrados)}\n")
for item in encontrados:
    print(f"- {item['Nombre']} | Código: {item['Codigo']} | Precio: {item['Precio']} | Marca: {item['Marca']}")

with open("procesadores_intel.csv", "w", newline="", encoding="utf-8-sig") as archivo:
    escritor = csv.DictWriter(archivo, fieldnames=["Nombre", "Precio", "Codigo", "Marca"], delimiter=";")
    escritor.writeheader()
    escritor.writerows(encontrados)

print("\n5. ¡Listo! Guardado en procesadores_intel.csv")