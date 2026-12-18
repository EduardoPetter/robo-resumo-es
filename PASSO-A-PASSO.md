# Robô Resumo ES — passo a passo de instalação

Como ele funciona depois de ligado:

1. A cada ~10 minutos o GitHub roda o robô (grátis).
2. Ele lê A Gazeta, Folha Vitória e Tribuna Online, ignora coluna, horóscopo, famosos e notícia de fora do ES.
3. O Gemini reescreve a notícia com outras palavras, o robô monta a arte no padrão Resumo ES e te manda no Telegram com dois botões: **✅ Postar** e **❌ Descartar**.
4. Tocou em Postar → na próxima rodada (até ~10 min) ele publica no @resumo.es. Se aprovar vários de uma vez, ele posta um por rodada, espaçado.
5. Post que você não responder em 24h é descartado sozinho.
6. Mandando `/status` para o robô no Telegram, ele responde quantos posts estão pendentes e na fila.

Você vai precisar de 5 "chaves". Separe um bloco de notas para ir colando cada uma:

| Nome | De onde vem |
|---|---|
| `TELEGRAM_TOKEN` | Passo 2 |
| `TELEGRAM_CHAT_ID` | Passo 2 |
| `GEMINI_API_KEY` | Passo 3 |
| `INSTAGRAM_TOKEN` | Passo 4 |
| `INSTAGRAM_USER_ID` | Passo 4 (número embaixo do nome da conta) |

> Essas chaves são senhas. Não mande para ninguém e não cole em conversa. Elas só vão dentro do GitHub, no Passo 6.

---

## Passo 1 — Deixar o @resumo.es como conta profissional

1. No celular, abra o Instagram logado no **@resumo.es**.
2. Toque na **sua foto** (canto inferior direito) para ir ao perfil.
3. Toque nas **três linhas ☰** (canto superior direito).
4. Desça até **Tipo de conta e ferramentas** (às vezes aparece como "Para profissionais").
5. Toque em **Mudar para conta profissional**.
6. Na categoria, busque e escolha **Site de notícias e mídia**.
7. Quando perguntar o tipo, escolha **Empresa**.
8. Pode pular as telas de "conectar Facebook" e "contato", não é necessário.

---

## Passo 2 — Criar o robô do Telegram

Use um robô **novo**, separado do robô de notícias de Viana. Se os dois usarem o mesmo, um "rouba" as mensagens do outro.

1. No Telegram, toque na **lupa** e busque **@BotFather** (o que tem selo azul de verificado).
2. Toque em **Iniciar** (ou envie `/start`).
3. Envie `/newbot`.
4. Ele pede o **nome**: envie `Robô Resumo ES`.
5. Ele pede o **usuário** (tem que terminar em `bot`): envie algo como `resumoes_aprova_bot`. Se já existir, tente outro.
6. Ele responde com uma mensagem que tem uma linha parecida com `7123456789:AAF...xyz`. **Esse é o `TELEGRAM_TOKEN`**. Copie e cole no bloco de notas.
7. Na mesma mensagem tem o link `t.me/resumoes_aprova_bot`. Toque nele, toque em **Iniciar** e envie `oi`.
8. Agora pegue o seu número de chat: no navegador do computador, abra este endereço trocando `SEU_TOKEN` pelo token do item 6 (sem espaços):
   `https://api.telegram.org/botSEU_TOKEN/getUpdates`
9. Vai aparecer um texto com `"chat":{"id":123456789,`. **Esse número é o `TELEGRAM_CHAT_ID`**. Copie só os números.
   - Se aparecer só `{"ok":true,"result":[]}`, mande outro `oi` para o robô e atualize a página (F5).

---

## Passo 3 — Chave grátis do Gemini

1. No computador, entre em **aistudio.google.com** com sua conta Google.
2. Se aparecer tela de termos, marque as caixas e toque em **Continuar**.
3. No menu da esquerda (ou no canto superior direito), clique em **Get API key** / **Obter chave de API**.
4. Clique no botão azul **Create API key** / **Criar chave de API**.
5. Se pedir projeto, escolha o que aparecer (ou "Create API key in new project").
6. Aparece uma chave começando com `AIza...`. Clique em **Copiar**. **Esse é o `GEMINI_API_KEY`**.

O plano grátis tem limite diário, mas o robô gasta no máximo 6 chamadas a cada 10 minutos, o que fica dentro.

---

## Passo 4 — Token do Instagram (painel da Meta)

Esse é o passo mais chato. A Meta muda os nomes dos botões com frequência. Se algo estiver diferente, me chama que eu te guio na tela.

**4.1 — Criar o app**
1. No computador, entre em **developers.facebook.com** e clique em **Entrar** (canto superior direito) com seu Facebook.
2. Se for a primeira vez, ele pede para **Registrar como desenvolvedor**: aceite, confirme seu e-mail/telefone e escolha qualquer opção em "o que você faz".
3. Clique em **Meus apps** (canto superior direito) e depois no botão verde **Criar app**.
4. **Nome do app:** `Resumo ES Robo`. E-mail: o seu. Clique em **Avançar**.
5. Em **Casos de uso**, marque **Gerenciar mensagens e conteúdo no Instagram** (pode aparecer como "Instagram API"). Clique em **Avançar**.
6. Em **Empresa/portfólio**, escolha **Não quero conectar um portfólio empresarial agora**. Clique em **Avançar**.
7. Na revisão, clique em **Criar app** e digite sua senha do Facebook se pedir.

**4.2 — Dar permissão de publicar**
1. No painel do app, menu da esquerda, clique em **Casos de uso**.
2. No cartão do Instagram, clique em **Personalizar**.
3. Clique em **Configuração da API com login do Instagram** (API setup with Instagram login).
4. Na lista de permissões, confira se estão **adicionadas** estas duas (se tiver botão "Adicionar" ao lado, clique):
   - `instagram_business_basic`
   - `instagram_business_content_publish`

**4.3 — Colocar o @resumo.es como testador** (necessário porque o app fica em modo de desenvolvimento, só para você)
1. Menu da esquerda: **Funções do app** → **Funções**.
2. Clique em **Adicionar pessoas** → escolha **Testador do Instagram** → digite `resumo.es` → **Adicionar**.
3. No celular, no Instagram do @resumo.es: **☰** → **Configurações e privacidade** → **Permissões do site** / **Apps e sites** → **Convites de testador** → **Aceitar**.
   - Se não achar no app, entre em **instagram.com** no computador → **Configurações** → **Apps e sites** → **Convites de testador**.

**4.4 — Gerar o token**
1. Volte em **Casos de uso** → **Personalizar** → **Configuração da API com login do Instagram**.
2. Na parte **"Gerar tokens de acesso"**, clique em **Adicionar conta**.
3. Faça login com o **@resumo.es** e clique em **Permitir**.
4. A conta aparece na lista. Ao lado dela, clique em **Gerar token**.
5. Marque a caixa de que entende os termos e **copie o token** (é bem longo, começa com `IG...`). **Esse é o `INSTAGRAM_TOKEN`**.

Com o login unificado (portfólio empresarial), o token **nunca expira**. Se você usou o login do Instagram (token começando com IG), ele vale 60 dias e o robô renova sozinho toda semana.

---

## Passo 5 — Subir o robô no GitHub

1. Entre em **github.com** (pode usar a conta nova que você criou para o robô de Viana).
2. No canto superior direito, clique no **+** → **New repository**.
3. **Repository name:** `robo-resumo-es`.
4. Marque **Public**. Precisa ser público, porque é de lá que o Instagram baixa a imagem do post. As chaves ficam escondidas nos segredos e ninguém vê.
5. Clique em **Create repository**.
6. Na página que abre, clique no link **uploading an existing file**.
7. Descompacte o arquivo `robo-resumo-es.zip` no seu computador. Abra a pasta e **arraste tudo que está dentro dela** (as pastas `robo`, `estado`, `posts`, `.github` e os arquivos) para a área cinza do GitHub.
8. Lá embaixo, clique em **Commit changes**.
9. **Confira se a pasta `.github` subiu:** na página do repositório deve aparecer uma pasta chamada `.github`. Se não aparecer (o Windows às vezes esconde), faça assim:
   - Clique em **Add file** → **Create new file**.
   - No nome do arquivo, digite exatamente: `.github/workflows/robo.yml`
   - Abra o arquivo `robo.yml` do zip no Bloco de Notas, copie tudo e cole na caixa grande.
   - Clique em **Commit changes** → **Commit changes**.

---

## Passo 6 — Colocar as chaves (segredos)

1. No repositório, clique na aba **Settings** (engrenagem, no alto).
2. Menu da esquerda: **Secrets and variables** → **Actions**.
3. Clique no botão verde **New repository secret**.
4. **Name:** `TELEGRAM_TOKEN` · **Secret:** cole o token do Passo 2 → **Add secret**.
5. Repita o item 3 e 4 para os outros quatro:
   - `TELEGRAM_CHAT_ID` → número do Passo 2
   - `GEMINI_API_KEY` → chave do Passo 3
   - `INSTAGRAM_TOKEN` → token do Passo 4
   - `INSTAGRAM_USER_ID` → número da conta do Passo 4 (ex.: 1784...)
6. Ainda em **Settings**, menu da esquerda: **Actions** → **General**.
7. Desça até **Workflow permissions**, marque **Read and write permissions** e clique em **Save**.

---

## Passo 7 — Ligar

1. Clique na aba **Actions** (no alto do repositório).
2. Se aparecer um aviso amarelo/verde pedindo para habilitar, clique em **I understand my workflows, go ahead and enable them**.
3. Na esquerda, clique em **Robô Resumo ES**.
4. À direita, clique em **Run workflow** → **Run workflow** (botão verde).
5. Em ~1 minuto o Telegram recebe: **"🤖 Robô do Resumo ES ligado!"**.
6. Na primeira vez ele só marca as notícias que já existem como "vistas", para não te mandar 40 de uma vez. A partir da próxima rodada (até 10 min), notícia nova chega para você aprovar.

Se der erro, a rodada aparece com um **X vermelho** na aba Actions. Clique nela → **rodar** → **Rodar o robô** e me mande print do texto vermelho.

---

## Ajustes (arquivo `robo/config.py`)

Para editar: no GitHub, abra `robo` → `config.py` → clique no **lápis ✏️** → mude → **Commit changes**.

- **Adicionar site:** copie uma linha de `FONTES` e troque nome e endereço do feed.
- **Ignorar mais assuntos:** adicione trechos de link em `IGNORAR_LINKS`.
- **Mais ou menos posts por dia:** `LIMITE_POSTS_24H` (máximo 50, regra do Instagram).
- **Hashtags:** `HASHTAGS`.
- **Frequência:** no arquivo `.github/workflows/robo.yml`, troque `*/10` por `*/15` (15 min) etc. Menos que 5 minutos o GitHub não aceita.
