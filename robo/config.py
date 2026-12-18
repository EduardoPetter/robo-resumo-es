"""Configurações do robô Resumo ES. Mude aqui o que quiser ajustar."""

# Sites de onde o robô puxa as notícias (feed RSS de cada um).
# Para adicionar outro site, copie uma linha e troque nome e endereço do feed.
FONTES = [
    {"nome": "A Gazeta", "feed": "https://www.agazeta.com.br/rss"},
    {"nome": "Folha Vitória", "feed": "https://www.folhavitoria.com.br/feed/"},
    {"nome": "Tribuna Online", "feed": "https://tribunaonline.com.br/feed"},
]

# Links que contêm qualquer um destes trechos são ignorados
# (colunas, horóscopo, famosos, publicidade etc.).
IGNORAR_LINKS = [
    "/hz/", "/colunas/", "/coluna/", "/famosos/", "/variedades/", "/social/",
    "/horoscopo", "/astrologia", "/entretenimento/", "/receita", "/patrocinado",
    "/publieditorial", "/conteudo-de-marca", "/opiniao/", "/artigos/", "/podcast",
    "/loterias", "/resultado-da-mega", "/jogo-do-bicho",
]

# Quantas notícias novas o robô analisa por rodada (cada uma gasta 1 chamada da IA).
MAX_NOVAS_POR_RODADA = 6

# Quantos posts aprovados ele publica por rodada (rodada a cada ~10 min).
# 1 = espaça as postagens mesmo que você aprove várias de uma vez.
POSTS_POR_RODADA = 1

# Limite de posts publicados em 24h (o Instagram permite 50 pela API).
LIMITE_POSTS_24H = 25

# Depois de quantas horas um post não aprovado é descartado sozinho.
HORAS_PARA_EXPIRAR_PENDENTE = 24

# Janela para considerar notícia repetida (mesmo assunto em sites diferentes).
HORAS_JANELA_REPETIDA = 48

# Notícias mais velhas que isso são ignoradas.
HORAS_IDADE_MAXIMA_NOTICIA = 12

# Modelo do Gemini (pode trocar pela variável GEMINI_MODELO no GitHub).
GEMINI_MODELO_PADRAO = "gemini-4-hydrogen"
# Se o modelo acima não existir na sua conta, o robô tenta estes, em ordem.
GEMINI_MODELOS_RESERVA = ["gemini-flash-latest", "gemini-2.5-flash"]

# Versão da API do Instagram.
INSTAGRAM_API_VERSAO = "v25.0"

# Hashtags fixas no fim da legenda.
HASHTAGS = "#EspiritoSanto #NoticiasES #Capixaba #ResumoES"
