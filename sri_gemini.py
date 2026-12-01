import csv
import json
import os
import time
from google import genai
from google.genai import types
from playwright.sync_api import sync_playwright
from pydantic import BaseModel

URL_SRI = "https://srienlinea.sri.gob.ec/sri-en-linea/SriRucWeb/ConsultaRuc/Consultas/consultaRuc"
MODELO = "gemini-3.8-flash"


class DatosRucSri(BaseModel):
    ruc: str
    razon_social: str
    estado_contribuyente: str
    clase_contribuyente: str = "No especificado"
    actividad_economica_principal: str = "No especificado"
    fecha_inicio_actividades: str = "No especificado"
    obligado_contabilidad: str = "No especificado"


def obtener_texto_sri(ruc: str) -> str:
    print("1. Abriendo la página de Consulta de RUC del SRI...")
    texto_visible = ""

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=False)
        pagina = navegador.new_page()
        pagina.goto(URL_SRI, wait_until="domcontentloaded", timeout=60000)
        pagina.wait_for_timeout(6000)

        campo_ruc = pagina.locator("#busquedarucid")
        try:
            campo_ruc.wait_for(state="visible", timeout=30000)
            campo_ruc.click()
            campo_ruc.fill(ruc)
            print(f"2. RUC escrito en #busquedarucid: {ruc}")
        except Exception:
            print("2. No apareció #busquedarucid a tiempo; revisa la ventana del navegador.")
            inputs = pagina.locator("input:visible")
            for i in range(inputs.count()):
                candidato = inputs.nth(i)
                id_attr = (candidato.get_attribute("id") or "").lower()
                if "buscar" not in id_attr:
                    try:
                        candidato.click(timeout=3000)
                        candidato.fill(ruc)
                        print(f"   RUC escrito en campo visible #{i} (id='{id_attr}').")
                        break
                    except Exception:
                        pass

        boton = pagina.locator(
            "button:visible:has-text('Consultar'), button:visible:has-text('Buscar')"
        ).first
        if boton.count() > 0:
            try:
                boton.click(timeout=5000)
                print("3. Clic en botón de consulta.")
            except Exception:
                print("3. Haz clic en el botón de consulta en la ventana si es necesario.")
        else:
            print("3. Realiza o confirma la consulta en la ventana del navegador.")

        # --- AQUÍ VA EL BLOQUE ACTUALIZADO ---
        input("\nCuando ya veas los datos del RUC en la ventana del navegador, presiona Enter aquí...")

        try:
            if not pagina.is_closed():
                texto_visible = pagina.inner_text("body")
                with open("resultado_sri.txt", "w", encoding="utf-8") as f:
                    f.write(texto_visible)
                print("4. Texto capturado y guardado en resultado_sri.txt.")
            else:
                print("4. La ventana del navegador ya estaba cerrada antes de leer el texto.")
        except Exception as e:
            print(f"4. No se pudo leer el texto de la página: {e}")

        try:
            navegador.close()
        except Exception:
            pass
        # ------------------------------------

    lineas_limpias = "\n".join(
        linea.strip() for linea in texto_visible.splitlines() if linea.strip()
    )
    return lineas_limpias[:25000]


def interpretar_ruc_con_gemini(texto_pagina: str, ruc_consultado: str) -> DatosRucSri:
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError(
            "Falta GEMINI_API_KEY. Configúrala en la terminal antes de ejecutar."
        )

    print("5. Enviando la información a Gemini para estructurar los datos del RUC...")
    cliente = genai.Client()

    prompt = f"""
Extrae la información del contribuyente correspondiente al RUC {ruc_consultado}
a partir del texto obtenido de la consulta pública del SRI de Ecuador.

Si algún dato no aparece en el texto, escribe "No especificado".

TEXTO DE LA PÁGINA:
{texto_pagina}
"""

    respuesta = None
    for intento in range(1, 6):
        try:
            respuesta = cliente.models.generate_content(
                model=MODELO,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=DatosRucSri,
                    temperature=0.1,
                ),
            )
            break
        except Exception as e:
            if "503" in str(e) and intento < 5:
                espera = intento * 8
                print(f"Modelo ocupado (503). Reintentando en {espera}s (intento {intento}/5)...")
                time.sleep(espera)
            else:
                raise

    if respuesta is None or respuesta.parsed is None:
        return DatosRucSri(
            ruc=ruc_consultado,
            razon_social="No especificado",
            estado_contribuyente="No especificado",
        )

    return respuesta.parsed


def main() -> None:
    ruc = input("Ingresa el número de RUC a consultar: ").strip()
    if not ruc:
        ruc = "1790016919001"

    texto = obtener_texto_sri(ruc)
    datos = interpretar_ruc_con_gemini(texto, ruc)

    print("\n6. Datos estructurados del RUC:\n")
    for campo, valor in datos.model_dump().items():
        print(f"- {campo}: {valor}")

    with open("resultado_sri_estructurado.json", "w", encoding="utf-8") as f_json:
        json.dump(datos.model_dump(), f_json, ensure_ascii=False, indent=2)

    with open("resultado_sri.csv", "w", newline="", encoding="utf-8-sig") as f_csv:
        escritor = csv.DictWriter(
            f_csv, fieldnames=list(datos.model_dump().keys()), delimiter=";"
        )
        escritor.writeheader()
        escritor.writerow(datos.model_dump())

    print("\n7. ¡Listo! Guardado en resultado_sri_estructurado.json y resultado_sri.csv")


if __name__ == "__main__":
    main()