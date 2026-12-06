@st.cache_resource
def carregar_modelo():
    return new_session("isnet-general-use")

def remover_fundo_para_branco(image_bytes):
    """Remove o fundo com IA (IS-Net + Alpha Matting) e aplica fundo branco em JPG."""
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
