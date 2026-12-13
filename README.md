# Bot Facebook Imagens (Loop 24h - Cloudflare Workers)

## Arquivos do Projeto
- `wrangler.toml`: Configuração do Worker Python, Cron (a cada 2 horas) e Banco D1.
- `schema.sql`: Estrutura das tabelas do banco D1 (inicia pausado aguardando `/start`).
- `src/entry.py`: Lógica completa do bot (sincronização do grupo Telegram, comandos e postagem na Página do Facebook).

## Passo a Passo Rápido (GitHub + Cloudflare)

1. **Banco D1 (Cloudflare):**
   - Crie um banco D1 chamado `facebook_imagens_db`.
   - Copie o **Database ID** e cole em `wrangler.toml` (substituindo `COLE_AQUI_O_ID_DO_SEU_BANCO_D1`).
   - Na aba **Console** do banco D1, cole o conteúdo de `schema.sql` e clique em **Execute**.

2. **GitHub:**
   - Crie um repositório (ex: `bot-facebook-imagens`) e envie os arquivos (`wrangler.toml`, `schema.sql`, `README.md` e `src/entry.py`).

3. **Worker na Cloudflare:**
   - Importe o repositório em **Workers & Pages -> Create -> Import a repository**.
   - Em **Settings -> Variables and Secrets**, adicione:
     - `FB_PAGE_ID` = `61597738941205`
     - `FB_PAGE_TOKEN` = `EAAPsu86YyYEBTAgbWbd8UJTeZB6P5frS9n2aeDwQoInwP3IqmUv7jEdFEYxAJJY8VMb5bQfAOSHoZB4S0OYVpVoVqmomyOwlYdWh209wJ1cAxKgLjRLSO9aAZB5znXnNffo942VHGZCZA2MJz5ldC3mv4q9iwB1X4rptnZBWpzO4kciEGsh4ne2vR29JjNgP77ZC3n8Y4u5HXyksaUEy7ksEz2XNYTQSKowSVgKA745nvGUiuYlUGApgASvZBtZC6ZBXczZAZCNFAqnNHuAYeBahfQ5d`
     - `TELEGRAM_BOT_TOKEN` = `9165005636:AAFzrEhCHh_-sdsHBC017-RXrTFY5SsaVBk`
     - `TELEGRAM_GROUP_ID` = `-1005739732501`

4. **Uso no Telegram:**
   - Adicione o bot como **Administrador** no grupo `-1005739732501`.
   - Envie as imagens no grupo e digite `/start` para iniciar o ciclo de 1 post a cada 2 horas.
