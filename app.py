import io
import os
import time
import hashlib
import requests
import pandas as pd
import streamlit as st
from PIL import Image
from rembg import remove, new_session

# Configuração da página
st.set_page_config(page_title="Removedor de Fundo 3P", layout="centered")

# Estilo visual (Roxo Netshoes)
st.markdown("""
    <style>
        .stButton>button {
            background-color: #3b0a5a;
            color: white;
            font-weight: bold;
            border-radius: 6px;
            width: 100%;
        }
        .stButton>button:hover {
            background-color: #26053b;
            color: white;
        }
        h1, h2, h3 { color: #3b0a5a; }
    </style>
""", unsafe_allow_html=True)

# Lê as credenciais dos Secrets do Streamlit
CLOUD_NAME = st.secrets.get("CLOUDINARY_CLOUD_NAME", os.environ.get("CLOUDINARY_CLOUD_NAME", ""))
API_KEY = st.secrets.get("CLOUDINARY_API_KEY", os.environ.get("CLOUDINARY_API_KEY", ""))
API_SECRET = st.secrets.get("CLOUDINARY_API_SECRET", os.environ.get("CLOUDINARY_API_SECRET", ""))

st.title("Removedor de Fundo com IA (Fundo Branco)")

if not (CLOUD_NAME and API_KEY and API_SECRET):
    st.error("Credenciais do Cloudinary não encontradas nos Secrets do Streamlit.")
    st.stop()

@st.cache_resource
def carregar_modelo():
    return new_session("isnet-general-use")

def remover_fundo_para_branco(image_bytes):
    """Remove o fundo com IA (IS-Net + Alpha Matting) e aplica fundo branco sólido em JPG."""
    sessao = carregar_modelo()
    sem_fundo = remove(
        image_bytes,
        session=sessao,
        post_process_mask=True,
        alpha_matting=True,
        alpha_matting_foreground_threshold=240,
        alpha_matting_background_threshold=10,
    )
    img_rgba = Image.open(io.BytesIO(sem_fundo)).convert("RGBA")
    fundo_branco = Image.new("RGBA", img_rgba.size, (255, 255, 255, 255))
    img_final = Image.alpha_composite(fundo_branco, img_rgba).convert("RGB")
    
    buffer = io.BytesIO()
    img_final.save(buffer, format="JPEG", quality=92)
    buffer.seek(0)
    return buffer

def upload_cloudinary(buffer_jpg, nome_arquivo):
    """Envia a imagem processada para o Cloudinary e retorna a URL segura."""
    timestamp = str(int(time.time()))
    string_to_sign = f"format=jpg&timestamp={timestamp}{API_SECRET}"
    signature = hashlib.sha1(string_to_sign.encode("utf-8")).hexdigest()
    
    url_api = f"https://api.cloudinary.com/v1_1/{CLOUD_NAME}/image/upload"
    data = {
        "api_key": API_KEY,
        "timestamp": timestamp,
        "signature": signature,
        "format": "jpg"
    }
    files = {"file": (f"{nome_arquivo}.jpg", buffer_jpg, "image/jpeg")}
    
    resp = requests.post(url_api, data=data, files=files, timeout=60)
    res_json = resp.json()
    
    if "secure_url" in res_json:
        return res_json["secure_url"]
    return f"ERRO CLOUDINARY: {res_json.get('error', {}).get('message', 'Erro desconhecido')}"

aba1, aba2 = st.tabs(["📊 Planilha em Massa (Excel)", "🖼️ Imagens do PC"])

# --- ABA 1: PLANILHA ---
with aba1:
    st.write("Envie a mesma planilha padrão (`ID SKU`, `Url Imagem 1` a `Url Imagem 6`).")
    arquivo_excel = st.file_uploader("Selecionar planilha (.xlsx)", type=["xlsx"])
    
    if arquivo_excel and st.button("PROCESSAR PLANILHA COM IA 🚀"):
        df = pd.read_excel(arquivo_excel, dtype=str)
        df_novo = df.copy()
        colunas_url = [c for c in ['Url Imagem 1', 'Url Imagem 2', 'Url Imagem 3', 'Url Imagem 4', 'Url Imagem 5', 'Url Imagem 6'] if c in df.columns]
        
        tarefas = []
        for idx, row in df.iterrows():
            for col in colunas_url:
                url = str(row[col]).strip()
                if url != "nan" and len(url) > 5:
                    if not url.startswith("http"):
                        url = "https://" + url
                    sku = str(row.get("ID SKU", f"linha_{idx}")).strip()
                    tarefas.append((idx, col, url, sku))
        
        if not tarefas:
            st.warning("Nenhum link válido encontrado nas colunas 'Url Imagem 1' a '6'.")
        else:
            barra = st.progress(0)
            status = st.empty()
            
            for i, (idx, col, url, sku) in enumerate(tarefas):
                status.text(f"Processando {i+1}/{len(tarefas)} — SKU: {sku} ({col})...")
                try:
                    r = requests.get(url, timeout=30)
                    r.raise_for_status()
                    img_branca = remover_fundo_para_branco(r.content)
                    nova_url = upload_cloudinary(img_branca, f"{sku}_{col}")
                    df_novo.at[idx, col] = nova_url
                except Exception as e:
                    df_novo.at[idx, col] = f"ERRO: {str(e)}"
                barra.progress((i + 1) / len(tarefas))
            
            status.success("✅ Processamento concluído!")
            
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                df_novo.to_excel(writer, index=False)
            output.seek(0)
            
            st.download_button(
                label="📥 Baixar Planilha Pronta (.xlsx)",
                data=output,
                file_name="IMAGENS_FUNDO_BRANCO_NETSHOES.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

# --- ABA 2: IMAGENS LOCAIS ---
with aba2:
    st.write("Envie imagens direto do seu computador para remover o fundo e gerar o link.")
    arquivos_img = st.file_uploader("Selecionar imagens", type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True)
    
    if arquivos_img and st.button("REMOVER FUNDO E GERAR LINKS"):
        for arq in arquivos_img:
            with st.spinner(f"Processando {arq.name}..."):
                try:
                    img_branca = remover_fundo_para_branco(arq.read())
                    link = upload_cloudinary(img_branca, arq.name.rsplit(".", 1)[0])
                    st.image(img_branca, width=200, caption=arq.name)
                    st.code(link, language=None)
                except Exception as e:
                    st.error(f"Erro em {arq.name}: {e}")
