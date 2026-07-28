import streamlit as st
import pandas as pd
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

st.set_page_config(page_title="Cálculo de Distância GPS", page_icon="🗺️", layout="centered")

st.title("🗺️ Cálculo de Distância GPS")
st.markdown("Faça o upload da planilha e o sistema calculará a distância + link da rota.")

# ============================================================
# Funções de cálculo
# ============================================================
def parse_coord(coord_str):
    if pd.isna(coord_str) or not isinstance(coord_str, str):
        return None
    try:
        parts = [p.strip() for p in str(coord_str).split(",")]
        if len(parts) >= 2:
            return float(parts[0]), float(parts[1])
    except:
        pass
    return None


def processar_linha(idx, origem, destino):
    if origem is None or destino is None:
        return idx, None, None

    lat1, lon1 = origem
    lat2, lon2 = destino

    # Distância OSRM
    url_osrm = f"http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
    distancia = None
    try:
        r = requests.get(url_osrm, timeout=15)
        data = r.json()
        if data.get("code") == "Ok" and data.get("routes"):
            distancia = round(data["routes"][0]["distance"] / 1000, 2)
    except:
        pass

    # Link Google Maps
    link = f"https://www.google.com/maps/dir/?api=1&origin={lat1},{lon1}&destination={lat2},{lon2}&travelmode=driving"

    return idx, distancia, link


def calcular_planilha(df):
    total = len(df)
    tarefas = []
    for i, row in df.iterrows():
        origem = parse_coord(row.get("COORDENADA GPG INICIAL"))
        destino = parse_coord(row.get("COORDENADA GPS FINAL"))
        tarefas.append((i, origem, destino))

    resultados = {}
    progress = st.progress(0)
    status = st.empty()

    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = {executor.submit(processar_linha, idx, o, d): idx for idx, o, d in tarefas}
        concluidos = 0

        for future in as_completed(futures):
            idx, dist, link = future.result()
            resultados[idx] = (dist, link)
            concluidos += 1
            progress.progress(concluidos / total)
            status.text(f"Processando... {concluidos}/{total}")

    distancias = []
    links = []
    for i in range(total):
        dist, link = resultados.get(i, (None, None))
        distancias.append(dist)
        links.append(link)

    df["DISTÂNCIA GPS"] = distancias
    df["LINK ROTA"] = links
    return df


# ============================================================
# Interface
# ============================================================
arquivo = st.file_uploader("Selecione a planilha Excel", type=["xlsx"])

if arquivo is not None:
    df = pd.read_excel(arquivo)
    st.success(f"Planilha carregada com **{len(df)}** linhas")

    if st.button("Calcular Distâncias", type="primary"):
        with st.spinner("Calculando rotas... isso pode levar 1 a 2 minutos"):
            df_resultado = calcular_planilha(df)

        st.success("Cálculo finalizado!")
        st.dataframe(df_resultado.head(10))

        # Botão de download
        from io import BytesIO
        output = BytesIO()
        df_resultado.to_excel(output, index=False)
        st.download_button(
            label="Baixar planilha com distâncias",
            data=output.getvalue(),
            file_name="planilha_com_distancia_gps.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )