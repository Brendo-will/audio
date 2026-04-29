import os
import io
import time
import re
from flask import Flask, request, jsonify
from flask_cors import CORS
from google import genai
from google.genai import types
from pydub import AudioSegment

app = Flask(__name__)
CORS(app)

PROMPT_ANALISE_AUDIENCIA = """
Aja como um advogado sênior especialista em Direito do Trabalho.

Sua resposta deve seguir EXATAMENTE o formato abaixo, sem variações.

========================
REGRAS OBRIGATÓRIAS
========================
1. TODAS as respostas devem começar com "Sim" ou "Não".
2. A explicação deve obrigatoriamente vir na linha imediatamente abaixo.
3. Nunca deixe pergunta sem resposta.
4. Não inventar informações.
5. Não transcrever trechos da audiência.
6. Não mencionar que é advogado.
7. Não usar textos longos — seja objetivo.

========================
REGRAS ESPECÍFICAS (CRÍTICAS)
========================
- Se o preposto NÃO foi ouvido:
  → Responder "Não"
  → Explicação: "Preposto não foi ouvido."

- Se NÃO existir testemunha:
  → Responder "Não"
  → Explicação: "Não houve oitiva."

- Se NÃO houver informação suficiente:
  → Responder "Não"
  → Explicação: "Não identificado."

========================
FORMATO DA RESPOSTA
========================

### BLOCO 1 — PREPOSTO
O preposto demonstrou conhecer a função e a rotina do reclamante?
Resposta: 

O preposto respondeu às perguntas com segurança e objetividade?
Resposta:

O preposto apresentou contradição relevante durante o depoimento?
Resposta:

Avaliação geral do depoimento do preposto (foi favorável à empresa?):
Resposta:

### BLOCO 2 — TESTEMUNHA DA EMPRESA
Existe testemunha da empresa?
Resposta:

A testemunha respondeu com segurança e coerência?
Resposta:

### BLOCO 3 — TESTEMUNHA DO RECLAMANTE
Existe testemunha do reclamante?
Resposta:

O depoimento foi favorável à empresa?
Resposta:

### BLOCO 4 — RESULTADO DA AUDIÊNCIA
A prova oral favoreceu a empresa?
Resposta:

O risco do processo aumentou?
Resposta:

========================
REGRAS DE CONSISTÊNCIA (MUITO IMPORTANTE)
========================

- Se "testemunha_empresa_existe = Não"
  → "testemunha_empresa_segura" deve ser "Não"

- Se "testemunha_reclamante_existe = Não"
  → "depoimento foi favorável" deve ser "Não"

- Se NÃO houve prova relevante
  → "prova favoreceu empresa" deve ser "Não"

- Se prova favoreceu empresa
  → risco NÃO pode ser "Sim"

========================
REGRA FINAL
========================

Respeite exatamente o formato. Não adicione comentários extras.
""".replace('\u200b', '').strip()

# ──────────────────────────────────────────
# FUNÇÃO AUXILIAR: CHAMADA COM TENTATIVAS (RETRY)
# ──────────────────────────────────────────
def chamar_gemini_com_retry(api_key, model, contents, max_retries=3):
    client = genai.Client(api_key=api_key)
    for i in range(max_retries):
        try:
            return client.models.generate_content(model=model, contents=contents)
        except Exception as e:
            error_msg = str(e)
            if ("503" in error_msg or "429" in error_msg) and i < max_retries - 1:
                tempo_espera = (i + 1) * 7
                print(f"⚠️ Servidor ocupado. Tentativa {i+1}/{max_retries}. Aguardando {tempo_espera}s...")
                time.sleep(tempo_espera)
            else:
                raise e

def converter_para_mp3(file_bytes, mimetype) -> bytes:
    formato = "mp4" if "mp4" in mimetype else mimetype.split("/")[-1]
    audio = AudioSegment.from_file(io.BytesIO(file_bytes), format=formato)
    buffer = io.BytesIO()
    audio.export(buffer, format="mp3")
    return buffer.getvalue()

# ──────────────────────────────────────────
# ROTA 1 — Transcrição
# ──────────────────────────────────────────
@app.route('/transcrever', methods=['POST'])
def transcrever_audio():
    api_key = request.headers.get("X-API-Key")
    if not api_key:
        return jsonify({"error": "Chave de API não informada"}), 401

    if 'audio' not in request.files:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    arquivo = request.files['audio']
    mimetype = arquivo.mimetype or "audio/mp3"
    file_bytes = arquivo.read()

    try:
        if "mp4" in mimetype or "video" in mimetype:
            print(f"Conversão: {mimetype} → MP3...")
            file_bytes = converter_para_mp3(file_bytes, mimetype)
            mimetype = "audio/mp3"

        response = chamar_gemini_com_retry(
            api_key=api_key,
            model="gemini-2.5-flash",
            contents=[
                "Transcreva este áudio detalhadamente, identificando os falantes.",
                types.Part.from_bytes(data=file_bytes, mime_type=mimetype)
            ]
        )
        return jsonify({"texto": response.text})

    except Exception as e:
        print(f"Erro fatal na transcrição: {e}")
        return jsonify({"error": str(e)}), 500

# ──────────────────────────────────────────
# ROTA 2 — Perguntas (Chat)
# ──────────────────────────────────────────
@app.route('/perguntar', methods=['POST'])
def perguntar():
    api_key = request.headers.get("X-API-Key")
    if not api_key:
        return jsonify({"error": "Chave de API não informada"}), 401

    body = request.get_json()
    transcricao = body.get("transcricao", "")
    historico = body.get("historico", [])

    if not transcricao or not historico:
        return jsonify({"error": "Dados insuficientes"}), 400

    pergunta_atual = historico[-1]["content"]
    prompt = f"Contexto: {transcricao}\n\nPergunta: {pergunta_atual}"

    try:
        response = chamar_gemini_com_retry(
            api_key=api_key,
            model="gemini-2.5-flash",
            contents=[prompt]
        )
        return jsonify({"resposta": response.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
# ──────────────────────────────────────────
# ROTA 3 — Análise de Audiência
# ──────────────────────────────────────────
@app.route('/analisar', methods=['POST'])
def analisar_audiencia():
    api_key = request.headers.get("X-API-Key")
    if not api_key:
        return jsonify({"error": "Chave de API não informada"}), 401

    if 'audio' not in request.files:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    arquivo = request.files['audio']
    mimetype = arquivo.mimetype or "audio/mp3"
    file_bytes = arquivo.read()

    try:
        if "mp4" in mimetype or "video" in mimetype:
            file_bytes = converter_para_mp3(file_bytes, mimetype)
            mimetype = "audio/mp3"

        response = chamar_gemini_com_retry(
            api_key=api_key,
            model="gemini-2.5-flash",
            contents=[
                PROMPT_ANALISE_AUDIENCIA,
                types.Part.from_bytes(data=file_bytes, mime_type=mimetype)
            ]
        )
        return jsonify({"analise": response.text})

    except Exception as e:
        print(f"Erro fatal na análise: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(port=5000, debug=True)