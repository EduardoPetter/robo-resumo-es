"""Gera a arte do post (1080x1350) no padrão visual do Resumo ES."""
import io
import os

from PIL import Image, ImageDraw, ImageFont

PASTA_FONTES = os.path.join(os.path.dirname(__file__), "fontes")

AZUL_NOITE = (11, 27, 63)
ROSA = (255, 61, 127)
ROSA_ESCURO = (209, 31, 94)
PAPEL = (243, 239, 230)
BRANCO = (255, 255, 255)
CINZA_CLARO = (201, 209, 228)
CINZA_TEXTO = (42, 54, 85)

L, A = 1080, 1350
MARGEM = 72


def _fonte(nome, tamanho):
    return ImageFont.truetype(os.path.join(PASTA_FONTES, nome), tamanho)


def _texto_espacado(draw, xy, texto, fonte, cor, espaco):
    """Escreve letra por letra com espaçamento extra (efeito de tracking)."""
    x, y = xy
    for ch in texto:
        draw.text((x, y), ch, font=fonte, fill=cor)
        x += fonte.getlength(ch) + espaco
    return x


def _largura_espacada(texto, fonte, espaco):
    return sum(fonte.getlength(c) + espaco for c in texto) - espaco


def _quebrar(texto, fonte, largura_max):
    palavras = texto.split()
    linhas, atual = [], ""
    for p in palavras:
        teste = (atual + " " + p).strip()
        if fonte.getlength(teste) <= largura_max:
            atual = teste
        else:
            if atual:
                linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def _ajustar_titulo(titulo, nome_fonte, largura, tam_max, tam_min, max_linhas):
    """Diminui a fonte até o título caber no número de linhas."""
    tam = tam_max
    while tam >= tam_min:
        f = _fonte(nome_fonte, tam)
        # reserva espaço para o ponto rosa no fim
        linhas = _quebrar(titulo, f, largura)
        if len(linhas) <= max_linhas and f.getlength(linhas[-1] + ".") <= largura:
            return f, linhas, tam
        tam -= 4
    f = _fonte(nome_fonte, tam_min)
    linhas = _quebrar(titulo, f, largura)[:max_linhas]
    linhas[-1] = linhas[-1].rstrip(" ,.;:") + "…"
    return f, linhas, tam_min


def _desenhar_titulo(draw, x, y, linhas, fonte, tam, cor, entrelinha=1.04):
    passo = int(tam * entrelinha)
    for i, linha in enumerate(linhas):
        draw.text((x, y + i * passo), linha, font=fonte, fill=cor)
    ultima = linhas[-1]
    if not ultima.endswith("…"):
        px = x + fonte.getlength(ultima)
        draw.text((px, y + (len(linhas) - 1) * passo), ".", font=fonte, fill=ROSA)
    return y + len(linhas) * passo


def _marca(draw, x_dir, y, tam, cor):
    """Escreve 'resumo.es' alinhado à direita em x_dir."""
    f = _fonte("Archivo-ExtraBold.ttf", tam)
    partes = [("resumo", cor), (".", ROSA), ("es", cor)]
    larg = sum(f.getlength(t) for t, _ in partes)
    x = x_dir - larg
    for t, c in partes:
        draw.text((x, y), t, font=f, fill=c)
        x += f.getlength(t)


def _recortar_cobrir(img, largura, altura):
    """Recorta a foto para preencher a área (como object-fit: cover)."""
    img = img.convert("RGB")
    proporcao = max(largura / img.width, altura / img.height)
    nova = img.resize((int(img.width * proporcao + 0.5), int(img.height * proporcao + 0.5)), Image.LANCZOS)
    esq = (nova.width - largura) // 2
    topo = (nova.height - altura) // 3  # puxa um pouco para cima (rostos costumam estar no alto)
    return nova.crop((esq, topo, esq + largura, topo + altura))


def arte_com_foto(titulo, local, veiculo, foto_bytes):
    img = Image.new("RGB", (L, A), AZUL_NOITE)
    draw = ImageDraw.Draw(img)
    altura_foto = 760
    foto = Image.open(io.BytesIO(foto_bytes))
    img.paste(_recortar_cobrir(foto, L, altura_foto), (0, 0))

    # crédito da foto
    f_cred = _fonte("IBMPlexMono-Medium.ttf", 18)
    cred = f"FOTO: REPRODUÇÃO/{veiculo.upper()}"
    larg = _largura_espacada(cred, f_cred, 1.5)
    faixa = Image.new("RGBA", (int(larg) + 32, 40), (11, 27, 63, 200))
    img.paste(faixa, (MARGEM - 16, altura_foto - 40 - 16), faixa)
    _texto_espacado(draw, (MARGEM, altura_foto - 40 - 16 + 9), cred, f_cred, BRANCO, 1.5)

    # rótulo do local
    f_rot = _fonte("IBMPlexMono-SemiBold.ttf", 24)
    y = altura_foto + 56
    draw.rectangle((MARGEM, y + 8, MARGEM + 14, y + 22), fill=ROSA)
    _texto_espacado(draw, (MARGEM + 28, y), local.upper(), f_rot, ROSA, 3)

    # título
    f_tit, linhas, tam = _ajustar_titulo(titulo, "Archivo-ExtraBold.ttf", L - 2 * MARGEM, 86, 58, 3)
    _desenhar_titulo(draw, MARGEM, y + 52, linhas, f_tit, tam, BRANCO)

    # rodapé
    y_rod = A - 56 - 34
    draw.line((MARGEM, y_rod - 26, L - MARGEM, y_rod - 26), fill=(52, 66, 99), width=1)
    f_fonte = _fonte("IBMPlexMono-Medium.ttf", 22)
    _texto_espacado(draw, (MARGEM, y_rod + 6), f"FONTE: {veiculo.upper()}", f_fonte, CINZA_CLARO, 2.2)
    _marca(draw, L - MARGEM, y_rod - 2, 34, BRANCO)
    return img


def arte_so_texto(titulo, resumo, local, veiculo, data_txt):
    img = Image.new("RGB", (L, A), PAPEL)
    draw = ImageDraw.Draw(img)
    m = 80

    # topo
    f_marca_x = L - m
    f_tmp = _fonte("Archivo-ExtraBold.ttf", 36)
    larg_marca = sum(f_tmp.getlength(t) for t in ("resumo", ".", "es"))
    _marca(draw, m + larg_marca, m - 6, 36, AZUL_NOITE)
    f_data = _fonte("IBMPlexMono-Medium.ttf", 22)
    larg_data = _largura_espacada(data_txt, f_data, 2.2)
    _texto_espacado(draw, (f_marca_x - larg_data, m), data_txt, f_data, (74, 85, 115), 2.2)

    # título e resumo
    f_tit, linhas, tam = _ajustar_titulo(titulo, "Archivo-ExtraBold.ttf", L - 2 * m, 112, 70, 4)
    f_res = _fonte("Archivo-Regular.ttf", 34)
    linhas_res = _quebrar(resumo, f_res, 880)[:5]
    altura_bloco = 24 + 40 + len(linhas) * int(tam * 1.0) + 40 + len(linhas_res) * 48
    y = max(260, (A - altura_bloco) // 2)

    f_rot = _fonte("IBMPlexMono-SemiBold.ttf", 24)
    draw.rectangle((m, y + 8, m + 14, y + 22), fill=ROSA_ESCURO)
    _texto_espacado(draw, (m + 28, y), local.upper(), f_rot, ROSA_ESCURO, 3)
    y = _desenhar_titulo(draw, m, y + 64, linhas, f_tit, tam, AZUL_NOITE, entrelinha=1.0)
    y += 40
    for i, linha in enumerate(linhas_res):
        draw.text((m, y + i * 48), linha, font=f_res, fill=CINZA_TEXTO)

    # rodapé
    y_rod = A - 72 - 30
    draw.line((m, y_rod - 28, L - m, y_rod - 28), fill=AZUL_NOITE, width=2)
    f_fonte = _fonte("IBMPlexMono-Medium.ttf", 22)
    _texto_espacado(draw, (m, y_rod), f"FONTE: {veiculo.upper()}", f_fonte, AZUL_NOITE, 2.2)
    xd = L - m
    for i, w in enumerate((96, 66, 34)):
        yy = y_rod - 4 + i * 16
        draw.rectangle((xd - w - (16 if i == 2 else 0), yy, xd - (16 if i == 2 else 0), yy + 8), fill=AZUL_NOITE)
    draw.rectangle((xd - 8, y_rod - 4 + 32, xd, y_rod - 4 + 40), fill=ROSA)
    return img


def gerar_arte(caminho_saida, titulo, resumo, local, veiculo, data_txt, foto_bytes=None):
    """Gera a arte e salva em JPG. Usa o modelo com foto se houver foto válida."""
    titulo = titulo.strip().rstrip(".:;, ")
    img = None
    if foto_bytes:
        try:
            img = arte_com_foto(titulo, local, veiculo, foto_bytes)
        except Exception as e:  # foto corrompida ou formato estranho
            print(f"  aviso: não consegui usar a foto ({e}); usando modelo só texto")
    if img is None:
        img = arte_so_texto(titulo, resumo, local, veiculo, data_txt)
    img.save(caminho_saida, "JPEG", quality=92)
    return caminho_saida
