from workers import WorkerEntrypoint, Response
import json
import random
import traceback
from pyodide.ffi import to_js
from js import fetch, Object

# Token permanente da Página do Facebook (Um pensador pensante)
FB_PAGE_TOKEN_DEFAULT = "EAAPsu86YyYEBTIkFRDngrI1toGb0d6ivkwj8dXFOsCwsAcnUr6KC9f3i0p4oTnNfGOXZBa9nN00W76EvfFmwRqLhDliZAQlhScG8M7xkQggFF4NF80aJhIPMTv4N7kPyVAeZAenSHlx8aUZCxJe7zJ08KrPVFQJvHfGFga36ZABadXCgxi5rJnCnvkuXjxxYXik7GP45s"
FB_PAGE_ID_DEFAULT = "1504099392790806"

# Hashtags automáticas usadas nas postagens (edite livremente como preferir)
HASHTAGS_BASE = [
    "#inspiracao", "#motivacao", "#foco", "#sucesso", "#reflexao",
    "#positividade", "#bomdia", "#frases", "#empreendedorismo", "#crescimento",
    "#mentalidade", "#sabedoria", "#determinacao", "#evolucao", "#fe"
]

def gerar_hashtags(qtd=5):
    escolhidas = random.sample(HASHTAGS_BASE, min(qtd, len(HASHTAGS_BASE)))
    return " ".join(escolhidas)

def py_row(row):
    if row is None:
        return None
    if hasattr(row, "to_py"):
        return row.to_py()
    if isinstance(row, dict):
        return row
    return dict(row)

async def js_fetch(url, method="GET", headers=None, body=None):
    opts = {"method": method}
    if headers:
        opts["headers"] = headers
    if body is not None:
        opts["body"] = body
    js_opts = to_js(opts, dict_converter=Object.fromEntries)
    resp = await fetch(url, js_opts)
    text = await resp.text()
    try:
        return resp.status, json.loads(text)
    except Exception:
        return resp.status, {"raw": text}

class Default(WorkerEntrypoint):
    async def garantir_tabelas(self):
        await self.env.DB.prepare(
            "CREATE TABLE IF NOT EXISTS config_bot (chave TEXT PRIMARY KEY, valor TEXT)"
        ).run()
        await self.env.DB.prepare(
            """CREATE TABLE IF NOT EXISTS fila_imagens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id TEXT UNIQUE,
                legenda_original TEXT,
                postado_no_ciclo INTEGER DEFAULT 0,
                criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
            )"""
        ).run()

    async def fetch(self, request):
        try:
            await self.garantir_tabelas()
            url = str(request.url)

            if "/sync" in url:
                res = await self.sincronizar_telegram()
                return Response(
                    json.dumps(res, ensure_ascii=False),
                    headers={"Content-Type": "application/json; charset=utf-8"}
                )

            if "/testar" in url:
                await self.set_config("pausado", "0")
                resultado = await self.processar_ciclo(ignorar_pausa=True, avisar_telegram=True)
                return Response(
                    json.dumps(resultado, ensure_ascii=False),
                    headers={"Content-Type": "application/json; charset=utf-8"}
                )

            return Response(
                "Bot Facebook Imagens Online! Acesse /sync para ler o Telegram ou /testar para publicar agora.",
                headers={"Content-Type": "text/plain; charset=utf-8"}
            )
        except Exception:
            return Response(
                f"Erro interno:\n{traceback.format_exc()}",
                status=500,
                headers={"Content-Type": "text/plain; charset=utf-8"}
            )

    async def scheduled(self, controller, env, ctx):
        try:
            await self.garantir_tabelas()
            await self.processar_ciclo(ignorar_pausa=False, avisar_telegram=True)
        except Exception as e:
            await self.enviar_msg_telegram(f"❌ Erro interno no agendador (cron): {str(e)}")

    async def get_config(self, chave, padrao="1"):
        raw = await self.env.DB.prepare("SELECT valor FROM config_bot WHERE chave = ?").bind(chave).first()
        row = py_row(raw)
        return str(row["valor"]) if row and row.get("valor") is not None else padrao

    async def set_config(self, chave, valor):
        await self.env.DB.prepare(
            "INSERT INTO config_bot (chave, valor) VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor"
        ).bind(chave, str(valor)).run()

    async def enviar_msg_telegram(self, texto):
        bot_token = self.env.TELEGRAM_BOT_TOKEN
        chat_id = str(self.env.TELEGRAM_GROUP_ID)
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = json.dumps({"chat_id": chat_id, "text": texto})
        await js_fetch(url, method="POST", headers={"Content-Type": "application/json"}, body=payload)

    async def sincronizar_telegram(self):
        bot_token = self.env.TELEGRAM_BOT_TOKEN
        grupo_alvo = str(self.env.TELEGRAM_GROUP_ID).strip()
        last_id = int(await self.get_config("last_update_id", "0"))

        url = f"https://api.telegram.org/bot{bot_token}/getUpdates?offset={last_id + 1}&limit=100"
        status, data = await js_fetch(url)
        if status != 200 or not data.get("ok"):
            return {"ok": False, "erro_telegram": data}

        updates = data.get("result", [])
        novo_last_id = last_id
        novas_fotos = []
        comandos_executados = []

        for upd in updates:
            upd_id = upd.get("update_id", 0)
            if upd_id > novo_last_id:
                novo_last_id = upd_id

            msg = upd.get("message") or upd.get("channel_post")
            if not msg:
                continue

            chat_id = str(msg.get("chat", {}).get("id", "")).strip()
            if chat_id != grupo_alvo:
                continue

            texto_bruto = (msg.get("text") or "").strip().lower()
            comando = texto_bruto.split("@")[0]

            if comando in ("/start", "/retomar"):
                await self.set_config("pausado", "0")
                comandos_executados.append(comando)
                await self.enviar_msg_telegram("▶️ Bot ATIVADO! Publicando 1 imagem a cada 2 horas em loop.")
                continue

            elif comando in ("/pausar", "/stop"):
                await self.set_config("pausado", "1")
                comandos_executados.append(comando)
                await self.enviar_msg_telegram("⏸️ Postagens automáticas no Facebook PAUSADAS. Envie /start para retomar.")
                continue

            elif comando == "/status":
                total = py_row(await self.env.DB.prepare("SELECT COUNT(*) as c FROM fila_imagens").first())
                restantes = py_row(await self.env.DB.prepare("SELECT COUNT(*) as c FROM fila_imagens WHERE postado_no_ciclo = 0").first())
                postadas = total["c"] - restantes["c"]
                pausado = await self.get_config("pausado", "1")
                st_txt = "AGUARDANDO /start ⏸️" if pausado == "1" else "ATIVO (1 post a cada 2h) ▶️"
                comandos_executados.append(comando)
                await self.enviar_msg_telegram(
                    f"📊 Status do Bot Facebook:\n• Estado: {st_txt}\n• Total de imagens na fila: {total['c']}\n• Já postadas no ciclo: {postadas}\n• Restantes neste ciclo: {restantes['c']}"
                )
                continue

            elif comando == "/postar":
                comandos_executados.append(comando)
                res = await self.publicar_proxima_imagem()
                await self.enviar_msg_telegram(res.get("mensagem", "Comando executado."))
                continue

            elif comando == "/limpar":
                await self.env.DB.prepare("DELETE FROM fila_imagens").run()
                comandos_executados.append(comando)
                await self.enviar_msg_telegram("🗑️ Fila de imagens limpa com sucesso.")
                continue

            fotos = msg.get("photo")
            if not fotos:
                continue

            melhor_foto = fotos[-1]
            file_id = melhor_foto.get("file_id")
            legenda = (msg.get("caption") or "").strip()

            if file_id:
                novas_fotos.append((file_id, legenda))

        adicionadas = len(novas_fotos)
        if adicionadas > 0:
            stmts = [
                self.env.DB.prepare(
                    "INSERT OR IGNORE INTO fila_imagens (file_id, legenda_original, postado_no_ciclo) VALUES (?, ?, 0)"
                ).bind(fid, leg)
                for fid, leg in novas_fotos
            ]
            await self.env.DB.batch(stmts)

        if novo_last_id > last_id:
            await self.set_config("last_update_id", novo_last_id)

        if adicionadas > 0:
            pausado = await self.get_config("pausado", "1")
            aviso = "Envie /start quando quiser iniciar as postagens." if pausado == "1" else "Publicação automática ativa (a cada 2h)."
            await self.enviar_msg_telegram(f"✅ {adicionadas} imagem(ns) salva(s) na fila! {aviso}")

        return {
            "ok": True,
            "updates_lidos": len(updates),
            "imagens_adicionadas": adicionadas,
            "comandos": comandos_executados
        }

    async def publicar_proxima_imagem(self):
        item = py_row(await self.env.DB.prepare(
            "SELECT id, file_id, legenda_original FROM fila_imagens WHERE postado_no_ciclo = 0 ORDER BY id ASC LIMIT 1"
        ).first())

        if not item:
            total = py_row(await self.env.DB.prepare("SELECT COUNT(*) as c FROM fila_imagens").first())
            if not total or total["c"] == 0:
                return {"ok": False, "mensagem": "⚠️ Nenhuma imagem na fila."}

            await self.env.DB.prepare("UPDATE fila_imagens SET postado_no_ciclo = 0").run()
            item = py_row(await self.env.DB.prepare(
                "SELECT id, file_id, legenda_original FROM fila_imagens WHERE postado_no_ciclo = 0 ORDER BY id ASC LIMIT 1"
            ).first())

        bot_token = self.env.TELEGRAM_BOT_TOKEN
        fb_token = FB_PAGE_TOKEN_DEFAULT
        page_id = str(getattr(self.env, "FB_PAGE_ID", FB_PAGE_ID_DEFAULT)).strip()

        st_file, data_file = await js_fetch(f"https://api.telegram.org/bot{bot_token}/getFile?file_id={item['file_id']}")
        if st_file != 200 or not data_file.get("ok"):
            return {"ok": False, "mensagem": f"❌ Erro ao buscar imagem #{item['id']} no Telegram: {data_file}"}

        file_path = data_file["result"]["file_path"]
        img_url = f"https://api.telegram.org/file/bot{bot_token}/{file_path}"

        hashtags = gerar_hashtags(5)
        legenda_orig = (item.get("legenda_original") or "").strip()
        if legenda_orig:
            caption_final = f"{legenda_orig}\n\n{hashtags}"
        else:
            caption_final = hashtags

        fb_url = f"https://graph.facebook.com/v21.0/{page_id}/photos"
        payload = json.dumps({
            "url": img_url,
            "caption": caption_final,
            "access_token": fb_token
        })

        st_fb, data_fb = await js_fetch(fb_url, method="POST", headers={"Content-Type": "application/json"}, body=payload)

        if st_fb == 200 and data_fb.get("id"):
            await self.env.DB.prepare("UPDATE fila_imagens SET postado_no_ciclo = 1 WHERE id = ?").bind(item["id"]).run()
            return {"ok": True, "mensagem": f"🚀 Imagem #{item['id']} publicada na Página do Facebook! ID Post: {data_fb.get('id')}"}
        else:
            return {"ok": False, "mensagem": f"❌ Erro ao postar imagem #{item['id']} no Facebook: {data_fb}"}

    async def processar_ciclo(self, ignorar_pausa=False, avisar_telegram=False):
        await self.sincronizar_telegram()

        if not ignorar_pausa:
            pausado = await self.get_config("pausado", "1")
            if pausado == "1":
                return {"ok": True, "mensagem": "Aguardando comando /start no grupo."}

        res = await self.publicar_proxima_imagem()
        if avisar_telegram and res.get("mensagem"):
            await self.enviar_msg_telegram(res["mensagem"])
        return res
