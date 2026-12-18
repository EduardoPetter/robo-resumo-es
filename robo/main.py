"""
Robô Resumo ES
--------------
A cada rodada (o GitHub roda a cada ~10 min):
  1. Lê os botões que você tocou no Telegram (Postar / Descartar).
  2. Publica no Instagram o próximo post aprovado.
  3. Busca notícias novas nos feeds do ES, pede à IA (Gemini) para reescrever,
     gera a arte e manda para você aprovar no Telegram.
O estado (o que já viu, o que está pendente, o que já postou) fica na pasta estado/.
"""
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser
import requests
import trafilatura

sys.path.insert(0, os.path.dirname(__file__))
import config  # noqa: E402
from arte import gerar_arte  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_ESTADO = os.path.join(RAIZ, "estado")
PASTA_POSTS = os.path.join(RAIZ, "posts")
FUSO_BR = timezone(timedelta(hours=-3))
AGORA = datetime.now(timezone.utc)
UA = {"User-Agent": "Mozilla/5.0 (compatible; ResumoES-bot/1.0; +https://instagram.com/resumo.es)"}

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = str(os.environ.get("TELEGRAM_CHAT_ID", ""))
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELO = os.environ.get("GEMINI_MODELO") or config.GEMINI_MODELO_PADRAO
IG_TOKEN = os.environ.get("INSTAGRAM_TOKEN", "")
IG_USER_ID = os.environ.get("INSTAGRAM_USER_ID", "").strip()
# Token do "login do Instagram" começa com IG e usa graph.instagram.com.
# Token do "login unificado" (portfólio empresarial) usa graph.facebook.com.
IG_HOST = "graph.instagram.com" if IG_TOKEN.startswith("IG") else "graph.facebook.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
MODO_TESTE = os.environ.get("MODO_TESTE", "") == "1"


# ---------------------------------------------------------------- estado
def ler(nome, padrao):
    caminho = os.path.join(PASTA_ESTADO, nome)
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    return padrao


def salvar(nome, dados):
    os.makedirs(PASTA_ESTADO, exist_ok=True)
    with open(os.path.join(PASTA_ESTADO, nome), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat()


def de_iso(txt):
    return datetime.fromisoformat(txt)


# ---------------------------------------------------------------- utilidades
def normalizar(txt):
    txt = unicodedata.normalize("NFKD", txt.lower())
    txt = "".join(c for c in txt if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", " ", txt)


PALAVRAS_VAZIAS = set("a o as os de do da dos das e em no na nos nas um uma para por com que se ao aos sao apos sobre".split())


def palavras_chave(txt):
    return {p for p in normalizar(txt).split() if len(p) > 2 and p not in PALAVRAS_VAZIAS}


def parecido(a, b):
    pa, pb = palavras_chave(a), palavras_chave(b)
    if not pa or not pb:
        return 0.0
    return len(pa & pb) / len(pa | pb)


def id_de(link):
    return hashlib.sha1(link.encode()).hexdigest()[:12]


# ---------------------------------------------------------------- telegram
def tg(metodo, **kwargs):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{metodo}"
    for tentativa in range(3):
        try:
            r = requests.post(url, timeout=60, **kwargs)
            dados = r.json()
            break
        except Exception as e:  # conexão caiu: tenta de novo
            print(f"  Telegram {metodo}: conexão falhou ({e}), tentando de novo")
            time.sleep(5)
    else:
        return {"ok": False, "description": "sem conexão com o Telegram"}
    if not dados.get("ok"):
        print(f"  Telegram {metodo} falhou: {dados.get('description')}")
    return dados


def tg_texto(texto):
    if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
        tg("sendMessage", data={"chat_id": TELEGRAM_CHAT_ID, "text": texto})


def tg_enviar_post(item, caminho_img):
    limite = 1020  # o Telegram aceita até 1024 caracteres na legenda da foto
    previa = item["legenda"] if len(item["legenda"]) <= limite else item["legenda"][:limite] + "…"
    botoes = {"inline_keyboard": [[
        {"text": "✅ Postar", "callback_data": f"ok:{item['id']}"},
        {"text": "❌ Descartar", "callback_data": f"no:{item['id']}"},
    ]]}
    with open(caminho_img, "rb") as f:
        r = tg("sendPhoto", data={"chat_id": TELEGRAM_CHAT_ID, "caption": previa,
                                  "reply_markup": json.dumps(botoes)},
               files={"photo": f})
    if r.get("ok"):
        return r["result"]["message_id"]
    return None


def tg_marcar(msg_id, status):
    tg("editMessageReplyMarkup", data={
        "chat_id": TELEGRAM_CHAT_ID, "message_id": msg_id,
        "reply_markup": json.dumps({"inline_keyboard": [[{"text": status, "callback_data": "x"}]]}),
    })


def ler_botoes(pendentes, aprovados):
    """Lê os toques nos botões desde a última rodada."""
    tg_estado = ler("telegram.json", {"offset": 0})
    r = tg("getUpdates", data={"offset": tg_estado["offset"], "timeout": 0,
                               "allowed_updates": json.dumps(["callback_query", "message"])})
    if not r.get("ok"):
        erro = r.get("description", "")
        print(f"  ERRO ao ler botões do Telegram: {erro}")
        if "webhook" in erro.lower():
            tg_texto("⚠️ Seu robô do Telegram está com um 'webhook' ligado, por isso não consigo ler os botões. "
                     "Me avise no Claude para eu desligar.")
        return
    print(f"  {len(r.get('result', []))} atualização(ões) do Telegram")
    for upd in r.get("result", []):
        tg_estado["offset"] = upd["update_id"] + 1
        cb = upd.get("callback_query")
        msg = upd.get("message")
        if msg and str(msg["chat"]["id"]) == TELEGRAM_CHAT_ID and msg.get("text", "").strip() == "/status":
            tg_texto(f"Robô ativo. Pendentes: {len(pendentes)} · Na fila para postar: {len(aprovados)}")
            continue
        if not cb:
            continue
        # só aceita botões do seu próprio chat
        if str(cb["message"]["chat"]["id"]) != TELEGRAM_CHAT_ID:
            continue
        acao, _, pid = cb.get("data", "").partition(":")
        item = pendentes.pop(pid, None)
        if not item:
            tg("answerCallbackQuery", data={"callback_query_id": cb["id"], "text": "Esse post já foi resolvido."})
            continue
        if acao == "ok":
            aprovados.append(item)
            tg("answerCallbackQuery", data={"callback_query_id": cb["id"], "text": "Na fila para postar!"})
            tg_marcar(cb["message"]["message_id"], f"⏳ Na fila ({len(aprovados)}º)")
        else:
            tg("answerCallbackQuery", data={"callback_query_id": cb["id"], "text": "Descartado."})
            tg_marcar(cb["message"]["message_id"], "❌ Descartado")
            apagar_imagem(item)
    salvar("telegram.json", tg_estado)


# ---------------------------------------------------------------- instagram
def ig_url(caminho):
    return f"https://{IG_HOST}/{config.INSTAGRAM_API_VERSAO}/{caminho}"


def ig_id_da_conta():
    if IG_USER_ID:
        return IG_USER_ID
    if IG_HOST == "graph.instagram.com":
        eu = requests.get(ig_url("me"), params={"fields": "user_id,username", "access_token": IG_TOKEN}, timeout=60).json()
        if "user_id" in eu:
            return eu["user_id"]
        raise RuntimeError(f"token do Instagram inválido: {eu}")
    raise RuntimeError("falta o segredo INSTAGRAM_USER_ID (ID da conta do Instagram, aparece no painel da Meta)")


def ig_publicar(item):
    imagem_publica = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/posts/{item['id']}.jpg"
    uid = ig_id_da_conta()
    c = requests.post(ig_url(f"{uid}/media"), data={
        "image_url": imagem_publica, "caption": item["legenda"], "access_token": IG_TOKEN}, timeout=120).json()
    if "id" not in c:
        raise RuntimeError(f"erro ao criar post: {c}")
    for _ in range(12):
        st = requests.get(ig_url(c["id"]), params={"fields": "status_code", "access_token": IG_TOKEN}, timeout=60).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram recusou a imagem: {st}")
        time.sleep(5)
    p = requests.post(ig_url(f"{uid}/media_publish"), data={
        "creation_id": c["id"], "access_token": IG_TOKEN}, timeout=120).json()
    if "id" not in p:
        raise RuntimeError(f"erro ao publicar: {p}")
    link = requests.get(ig_url(p["id"]), params={"fields": "permalink", "access_token": IG_TOKEN}, timeout=60).json()
    return link.get("permalink", "")


def ig_renovar_token():
    """Renova o token a cada 7 dias para ele não vencer (vale 60 dias)."""
    if IG_HOST != "graph.instagram.com":
        return  # token do login unificado não precisa renovar
    est = ler("instagram.json", {})
    ultima = est.get("renovado_em")
    if ultima and AGORA - de_iso(ultima) < timedelta(days=7):
        return
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": IG_TOKEN}, timeout=60).json()
    if "access_token" in r:
        est["renovado_em"] = iso(AGORA)
        salvar("instagram.json", est)
        if r["access_token"] != IG_TOKEN:
            tg_texto("⚠️ O Instagram gerou um token novo. Gere outro no painel da Meta e atualize o segredo INSTAGRAM_TOKEN no GitHub.")
        print("  token do Instagram renovado")
    else:
        print(f"  não renovou token: {r}")


_PUBLICADOS_NESTA_RODADA = [0]


def publicar_aprovados(aprovados, publicados):
    ultimas_24h = [p for p in publicados if AGORA - de_iso(p["publicado_em"]) < timedelta(hours=24)]
    feitos = _PUBLICADOS_NESTA_RODADA[0]
    while aprovados and feitos < config.POSTS_POR_RODADA:
        if len(ultimas_24h) >= config.LIMITE_POSTS_24H:
            print("  limite de posts em 24h atingido; fica na fila")
            return
        item = aprovados[0]
        try:
            if MODO_TESTE:
                link = "(modo teste: não postou)"
            else:
                link = ig_publicar(item)
        except Exception as e:
            item["tentativas"] = item.get("tentativas", 0) + 1
            print(f"  falha ao postar: {e}")
            if item["tentativas"] >= 3:
                aprovados.pop(0)
                tg_texto(f"❌ Não consegui postar depois de 3 tentativas:\n{item['titulo']}\n\nErro: {e}")
            return
        aprovados.pop(0)
        item["publicado_em"] = iso(AGORA)
        item["permalink"] = link
        publicados.append(item)
        ultimas_24h.append(item)
        feitos += 1
        _PUBLICADOS_NESTA_RODADA[0] = feitos
        if item.get("msg_id"):
            tg_marcar(item["msg_id"], "✅ Postado")
        print(f"  POSTADO: {item['titulo']} {link}")


# ---------------------------------------------------------------- busca
def data_item(entrada):
    for campo in ("published", "updated"):
        if entrada.get(campo):
            try:
                return parsedate_to_datetime(entrada[campo]).astimezone(timezone.utc)
            except Exception:
                pass
    return AGORA


def foto_do_feed(entrada):
    for m in entrada.get("media_content", []) or []:
        if m.get("url"):
            return m["url"]
    for e in entrada.get("enclosures", []) or []:
        if e.get("href") and "image" in e.get("type", "image"):
            return e["href"]
    achou = re.search(r'<img[^>]+src="([^"]+)"', entrada.get("summary", "") or "")
    return achou.group(1) if achou else None


_ROBOTS = {}


def robots_permite(url):
    """Respeita o robots.txt de cada site."""
    from urllib import robotparser
    base = "/".join(url.split("/")[:3])
    if base not in _ROBOTS:
        rp = robotparser.RobotFileParser()
        try:
            rp.parse(requests.get(base + "/robots.txt", headers=UA, timeout=20).text.splitlines())
        except Exception:
            rp = None
        _ROBOTS[base] = rp
    rp = _ROBOTS[base]
    return True if rp is None else rp.can_fetch(UA["User-Agent"], url)


def itens_da_fonte(fonte):
    """Devolve [(link, titulo, foto, data)] de um feed RSS ou de uma página de notícias."""
    endereco = fonte.get("feed") or fonte.get("pagina")
    if not robots_permite(endereco):
        print(f"  {fonte['nome']}: o site não permite robôs, pulei")
        return []
    if "feed" in fonte:
        r = requests.get(fonte["feed"], headers=UA, timeout=40)
        feed = feedparser.parse(r.content)
        return [(e.get("link", ""), html.unescape(e.get("title", "")).strip(), foto_do_feed(e), data_item(e))
                for e in feed.entries[:30]]
    r = requests.get(fonte["pagina"], headers=UA, timeout=40)
    links, vistos_aqui = [], set()
    for achado in re.findall(fonte["padrao"], r.text):
        link = html.unescape(achado)
        if link.startswith("/"):
            link = fonte.get("base", "") + link
        if link in vistos_aqui:
            continue
        vistos_aqui.add(link)
        data = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", link)
        quando = (datetime(int(data.group(1)), int(data.group(2)), int(data.group(3)), 23, 59, tzinfo=FUSO_BR)
                  .astimezone(timezone.utc) if data else AGORA)
        links.append((link, "", None, min(quando, AGORA)))
    return links[:20]


def titulo_da_pagina(link):
    try:
        r = requests.get(link, headers=UA, timeout=40)
        m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', r.text)
        if m:
            return html.unescape(m.group(1)).strip()
        m = re.search(r"<title>([^<]+)</title>", r.text)
        return html.unescape(m.group(1)).strip() if m else ""
    except Exception:
        return ""


def itens_instagram(usuario):
    """Posts recentes de uma conta profissional do Instagram (Business Discovery)."""
    if IG_HOST != "graph.facebook.com" or not IG_USER_ID:
        print(f"  @{usuario}: precisa do token do login unificado e do INSTAGRAM_USER_ID")
        return []
    campos = (f"business_discovery.username({usuario})"
              "{media.limit(12){caption,media_type,permalink,timestamp}}")
    r = requests.get(ig_url(IG_USER_ID), params={"fields": campos, "access_token": IG_TOKEN}, timeout=60).json()
    if "error" in r:
        raise RuntimeError(r["error"].get("message", r["error"]))
    itens = []
    for p in r.get("business_discovery", {}).get("media", {}).get("data", []):
        legenda = (p.get("caption") or "").strip()
        if len(legenda) < 60:  # post sem texto suficiente para virar notícia
            continue
        quando = datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(timezone.utc)
        titulo = legenda.split("\n")[0][:140]
        itens.append((p["permalink"], titulo, None, quando, legenda[:6000]))
    return itens


def buscar_novas(vistos, fontes_iniciadas):
    novas = []
    todas = list(config.FONTES) + [{"nome": f"@{u.lstrip('@')}", "instagram": u.lstrip("@")}
                                   for u in getattr(config, "INSTAGRAM_FONTES", [])]
    for fonte in todas:
        try:
            if "instagram" in fonte:
                itens = itens_instagram(fonte["instagram"])
            else:
                itens = [(*i, None) for i in itens_da_fonte(fonte)]
        except Exception as e:
            print(f"  {fonte['nome']} falhou: {e}")
            if "instagram" in fonte:
                est = ler("avisos.json", {})
                chave = "ig_" + fonte["instagram"]
                if not est.get(chave) or AGORA - de_iso(est[chave]) > timedelta(hours=6):
                    tg_texto(f"⚠️ Não consegui ler {fonte['nome']}: {str(e)[:200]}\n"
                             "(A página precisa ser conta profissional e pública.)")
                    est[chave] = iso(AGORA)
                    salvar("avisos.json", est)
            continue
        primeira_vez_fonte = fonte["nome"] not in fontes_iniciadas
        if primeira_vez_fonte and itens:
            # fonte nova: marca o que já existe como visto, para não inundar o Telegram
            fontes_iniciadas.append(fonte["nome"])
            for link, *_ in itens:
                if link:
                    vistos[id_de(link)] = iso(AGORA)
            print(f"  {fonte['nome']}: fonte nova, marquei {len(itens)} notícias atuais como vistas")
            continue
        for link, titulo, foto, quando, texto in itens:
            if not link or id_de(link) in vistos:
                continue
            vistos[id_de(link)] = iso(AGORA)
            if any(t in link.lower() for t in config.IGNORAR_LINKS):
                continue
            if AGORA - quando > timedelta(hours=config.HORAS_IDADE_MAXIMA_NOTICIA):
                continue
            novas.append({"id": id_de(link), "link": link, "veiculo": fonte["nome"],
                          "titulo_original": titulo, "foto": foto, "quando": iso(quando),
                          "texto": texto, "do_instagram": "instagram" in fonte})
    novas.sort(key=lambda n: n["quando"], reverse=True)
    return novas


def texto_da_materia(link):
    if not robots_permite(link):
        return "", None
    try:
        r = requests.get(link, headers=UA, timeout=40)
        bruto = r.text if r.ok else ""
        texto = trafilatura.extract(bruto, include_comments=False, include_tables=False) if bruto else None
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', bruto)
        foto = html.unescape(m.group(1)) if m else None
        if foto and foto.startswith("/"):
            foto = "/".join(link.split("/")[:3]) + foto
        return (texto or "")[:6000], foto
    except Exception as e:
        print(f"  não li a matéria: {e}")
        return "", None


def baixar_foto(url):
    if not url:
        return None
    try:
        r = requests.get(url, headers=UA, timeout=40)
        if r.ok and r.headers.get("content-type", "").startswith("image") and len(r.content) > 15000:
            return r.content
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- IA
PROMPT = """Você é editor da página de Instagram "Resumo ES", que resume notícias do Espírito Santo.
Leia a matéria abaixo (do site {veiculo}) e responda SOMENTE com um JSON neste formato:
{{
 "relevante": true ou false,
 "motivo": "por que não é relevante (se for o caso)",
 "local": "cidade do ES onde aconteceu, ou GRANDE VITÓRIA, ou ESPÍRITO SANTO",
 "titulo": "título novo, até 75 caracteres, sem ponto final",
 "resumo": "2 frases curtas com o essencial: o quê, onde, quando, quem",
 "legenda": "legenda do Instagram"
}}

Regras:
- relevante=false se: não acontece no ES, é coluna/opinião, horóscopo, famosos/celebridades, publicidade, receita, resultado de loteria, ou não é notícia.
- Escreva com SUAS palavras. Nunca copie frases da matéria. Mantenha os fatos, números e nomes exatamente como estão. Não invente nada.
- Tom neutro e jornalístico, sem opinião, sem sensacionalismo, sem emoji no título.
- Não cite nome de menor de idade nem de vítima de violência sexual.
- Legenda: primeiro parágrafo forte (1 frase), depois 2 ou 3 parágrafos curtos explicando, linguagem simples. Não coloque fonte nem hashtags (o robô adiciona).

Título original: {titulo}

Matéria:
{texto}
"""


def reescrever(nova, texto):
    corpo = {
        "contents": [{"role": "user", "parts": [{"text": PROMPT.format(
            veiculo=nova["veiculo"], titulo=nova["titulo_original"], texto=texto or "(só o título disponível)")}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    ultimo_erro = ""
    for modelo in [GEMINI_MODELO] + [m for m in config.GEMINI_MODELOS_RESERVA if m != GEMINI_MODELO]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        for tentativa in range(2):
            try:
                r = requests.post(url, headers={"x-goog-api-key": GEMINI_KEY}, json=corpo, timeout=45)
            except Exception as e:
                ultimo_erro = str(e)
                time.sleep(5)
                continue
            if r.status_code in (400, 403, 404):
                ultimo_erro = f"{modelo} {r.status_code}: {r.text[:200]}"
                print(f"  modelo {modelo} recusou ({r.status_code})")
                break
            if r.status_code in (429, 500, 503):
                ultimo_erro = f"{modelo} {r.status_code} (limite de uso ou instabilidade)"
                print(f"  modelo {modelo}: {r.status_code}, {'tentando de novo' if tentativa == 0 else 'indo para o próximo'}")
                time.sleep(10)
                continue
            r.raise_for_status()
            partes = r.json()["candidates"][0]["content"]["parts"]
            txt = "".join(p.get("text", "") for p in partes if not p.get("thought"))
            txt = txt.strip().removeprefix("```json").removesuffix("```").strip()
            return json.loads(txt)
    raise RuntimeError(f"nenhum modelo do Gemini respondeu. Último erro: {ultimo_erro}")


def montar_legenda(ia, veiculo, com_foto=True):
    linha_foto = f"📷 Foto: Reprodução/{veiculo}\n" if com_foto else ""
    return (f"{ia['legenda'].strip()}\n\n"
            f"📰 Fonte: {veiculo}\n"
            f"{linha_foto}\n"
            f"Siga @resumo.es para ficar por dentro do ES.\n\n"
            f"{config.HASHTAGS}")


def avisar_falha_ia(erro):
    """Avisa no Telegram no máximo a cada 3 horas."""
    est = ler("avisos.json", {})
    ultimo = est.get("ia")
    if ultimo and AGORA - de_iso(ultimo) < timedelta(hours=3):
        return
    tg_texto(f"⚠️ A IA (Gemini) não está respondendo, então as notícias estão paradas.\nErro: {erro[:300]}\n"
             "Confira a chave GEMINI_API_KEY no GitHub.")
    est["ia"] = iso(AGORA)
    salvar("avisos.json", est)


# ---------------------------------------------------------------- limpeza
def apagar_imagem(item):
    caminho = os.path.join(PASTA_POSTS, f"{item['id']}.jpg")
    if os.path.exists(caminho):
        os.remove(caminho)


def limpar(vistos, pendentes, publicados):
    for k in [k for k, v in vistos.items() if AGORA - de_iso(v) > timedelta(days=4)]:
        del vistos[k]
    for pid in [p for p, it in pendentes.items()
                if AGORA - de_iso(it["criado_em"]) > timedelta(hours=config.HORAS_PARA_EXPIRAR_PENDENTE)]:
        item = pendentes.pop(pid)
        if item.get("msg_id"):
            tg_marcar(item["msg_id"], "⌛ Expirou")
        apagar_imagem(item)
    antigos = [p for p in publicados if AGORA - de_iso(p["publicado_em"]) > timedelta(days=3)]
    for p in antigos:
        apagar_imagem(p)
    publicados[:] = [p for p in publicados if AGORA - de_iso(p["publicado_em"]) <= timedelta(days=7)]


# ---------------------------------------------------------------- principal
def main():
    faltando = [n for n, v in {"TELEGRAM_TOKEN": TELEGRAM_TOKEN, "TELEGRAM_CHAT_ID": TELEGRAM_CHAT_ID,
                               "GEMINI_API_KEY": GEMINI_KEY, "INSTAGRAM_TOKEN": IG_TOKEN}.items() if not v]
    if faltando and not MODO_TESTE:
        print("Faltam segredos no GitHub:", ", ".join(faltando))
        sys.exit(1)
    os.makedirs(PASTA_POSTS, exist_ok=True)

    vistos = ler("vistos.json", {})
    pendentes = ler("pendentes.json", {})
    aprovados = ler("aprovados.json", [])
    publicados = ler("publicados.json", [])
    fontes_iniciadas = ler("fontes.json", [])
    primeira_vez = not vistos and not fontes_iniciadas

    print("1) Lendo aprovações no Telegram")
    ler_botoes(pendentes, aprovados)

    print("2) Publicando aprovados")
    if IG_TOKEN and not MODO_TESTE:
        try:
            ig_renovar_token()
        except Exception as e:
            print(f"  renovação falhou: {e}")
    publicar_aprovados(aprovados, publicados)

    print("3) Buscando notícias novas")
    novas = buscar_novas(vistos, fontes_iniciadas)
    salvar("fontes.json", fontes_iniciadas)
    if primeira_vez:
        tg_texto("🤖 Robô do Resumo ES ligado! A partir de agora te mando as notícias novas do ES para aprovar.")

    recentes = [p["titulo"] for p in publicados] + [p["titulo"] for p in pendentes.values()] + [p["titulo"] for p in aprovados]
    recentes += [p.get("titulo_original", "") for p in list(pendentes.values()) + publicados]
    processadas = 0
    for nova in novas:
        if processadas >= config.MAX_NOVAS_POR_RODADA or \
                datetime.now(timezone.utc) - AGORA > timedelta(minutes=config.MINUTOS_MAX_POR_RODADA):
            # devolve para a próxima rodada
            vistos.pop(nova["id"], None)
            continue
        if not nova["titulo_original"]:
            nova["titulo_original"] = titulo_da_pagina(nova["link"])
        if any(parecido(nova["titulo_original"], t) > 0.45 for t in recentes if t):
            print(f"  repetida, pulei: {nova['titulo_original']}")
            continue
        processadas += 1
        print(f"  analisando: {nova['titulo_original']} ({nova['veiculo']})")
        if nova.get("do_instagram"):
            texto, foto_og = nova["texto"], None
        else:
            texto, foto_og = texto_da_materia(nova["link"])
        try:
            ia = reescrever(nova, texto)
        except Exception as e:
            print(f"  IA falhou: {e}")
            vistos.pop(nova["id"], None)  # tenta de novo na próxima
            avisar_falha_ia(str(e))
            break  # se a IA caiu, não adianta tentar as outras agora
        if not ia.get("relevante", True):
            print(f"  não relevante: {ia.get('motivo')}")
            continue
        foto = None if nova.get("do_instagram") else (baixar_foto(foto_og) or baixar_foto(nova["foto"]))
        data_txt = datetime.fromisoformat(nova["quando"]).astimezone(FUSO_BR).strftime("%d.%m.%Y")
        local = ia.get("local") or "Espírito Santo"
        if "/" not in local and local.upper() not in ("ESPÍRITO SANTO", "ESPIRITO SANTO"):
            local = f"{local} / ES"
        caminho = os.path.join(PASTA_POSTS, f"{nova['id']}.jpg")
        gerar_arte(caminho, ia["titulo"], ia.get("resumo", ""), local, nova["veiculo"], data_txt, foto)
        item = {**nova, "titulo": ia["titulo"], "legenda": montar_legenda(ia, nova["veiculo"], bool(foto)),
                "criado_em": iso(AGORA), "com_foto": bool(foto)}
        item["msg_id"] = tg_enviar_post(item, caminho) if TELEGRAM_TOKEN else None
        pendentes[item["id"]] = item
        recentes.append(item["titulo"])
        recentes.append(nova["titulo_original"])

    print("4) Conferindo aprovações de novo antes de terminar")
    ler_botoes(pendentes, aprovados)
    publicar_aprovados(aprovados, publicados)

    limpar(vistos, pendentes, publicados)
    salvar("vistos.json", vistos)
    salvar("pendentes.json", pendentes)
    salvar("aprovados.json", aprovados)
    salvar("publicados.json", publicados)
    print(f"Fim. Pendentes: {len(pendentes)} · Fila: {len(aprovados)} · Publicados (7 dias): {len(publicados)}")


if __name__ == "__main__":
    main()
